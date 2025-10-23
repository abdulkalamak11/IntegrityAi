"""
Deepfake Detection Pipeline - Core Model Architecture
Implements multi-branch ensemble for image/video authenticity detection
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as models
import timm
from typing import Dict, List, Tuple, Optional
import numpy as np


class ImageBackbone(nn.Module):
    """CNN backbone for image feature extraction using Xception or EfficientNet"""
    
    def __init__(self, backbone: str = 'xception', out_dim: int = 512, pretrained: bool = True):
        super().__init__()
        self.backbone_name = backbone
        
        if backbone == 'xception':
            # Use timm's Xception implementation
            self.feature_extractor = timm.create_model('xception', pretrained=pretrained)
            # Remove classifier and get feature dimension
            self.feature_dim = self.feature_extractor.num_features
        elif backbone.startswith('efficientnet'):
            # Use EfficientNet variants
            self.feature_extractor = timm.create_model(backbone, pretrained=pretrained)
            self.feature_dim = self.feature_extractor.num_features
        else:
            raise ValueError(f"Unsupported backbone: {backbone}")
        
        # Global pooling and projection
        self.global_pool = nn.AdaptiveAvgPool2d(1)
        self.projection = nn.Sequential(
            nn.Linear(self.feature_dim, out_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3)
        )
        
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Extract image features"""
        # Get features from backbone
        if self.backbone_name == 'xception':
            x = self.feature_extractor.forward_features(x)
        else:
            x = self.feature_extractor.forward_features(x)
        
        # Global pooling and projection
        x = self.global_pool(x).flatten(1)
        x = self.projection(x)
        return x


class FrequencyBranch(nn.Module):
    """Frequency/spectral analysis branch using FFT and wavelet features"""
    
    def __init__(self, input_size: int = 224, out_dim: int = 128):
        super().__init__()
        self.input_size = input_size
        
        # Small CNN for processing spectral maps
        self.conv_layers = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(128, 128, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool2d(4)
        )
        
        # Calculate output dimension
        self.feature_dim = 128 * 4 * 4
        self.projection = nn.Sequential(
            nn.Linear(self.feature_dim, out_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3)
        )
        
    def extract_fft_features(self, x: torch.Tensor) -> torch.Tensor:
        """Extract FFT magnitude features"""
        # Convert to grayscale for FFT
        if x.shape[1] == 3:
            gray = 0.299 * x[:, 0:1] + 0.587 * x[:, 1:2] + 0.114 * x[:, 2:3]
        else:
            gray = x
            
        # Compute FFT
        fft = torch.fft.fft2(gray)
        magnitude = torch.abs(fft)
        
        # Log magnitude for better dynamic range
        log_magnitude = torch.log(magnitude + 1e-8)
        
        return log_magnitude
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Extract frequency domain features"""
        # Extract FFT features
        fft_features = self.extract_fft_features(x)
        
        # Process through CNN
        features = self.conv_layers(fft_features)
        features = features.flatten(1)
        
        # Project to output dimension
        output = self.projection(features)
        return output


class ColorPhysicsBranch(nn.Module):
    """Color-physics branch for illuminant consistency and chromatic aberration detection"""
    
    def __init__(self, out_dim: int = 64):
        super().__init__()
        
        # Feature extraction layers
        self.feature_extractor = nn.Sequential(
            nn.Linear(256, 128),  # Will be adjusted based on actual feature count
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(128, out_dim),
            nn.ReLU(inplace=True)
        )
        
    def extract_illuminant_features(self, x: torch.Tensor) -> torch.Tensor:
        """Extract illuminant consistency features"""
        batch_size = x.shape[0]
        
        # Convert RGB to Lab color space
        lab = self.rgb_to_lab(x)
        
        # Extract a and b channels for illuminant analysis
        a_channel = lab[:, 1:2]  # Green-red axis
        b_channel = lab[:, 2:3]  # Blue-yellow axis
        
        # Compute per-patch illuminant estimates using Gray-World assumption
        # Split into patches and compute mean a, b values
        patch_size = 32
        patches_a = F.unfold(a_channel, kernel_size=patch_size, stride=patch_size)
        patches_b = F.unfold(b_channel, kernel_size=patch_size, stride=patch_size)
        
        # Compute mean illuminant per patch
        mean_a = patches_a.mean(dim=2)  # (B, num_patches)
        mean_b = patches_b.mean(dim=2)  # (B, num_patches)
        
        # Compute illuminant variance across patches
        illum_variance = torch.var(torch.stack([mean_a, mean_b], dim=2), dim=2)
        
        return illum_variance.flatten(1)  # (B, num_patches*2)
    
    def extract_chromatic_aberration_features(self, x: torch.Tensor) -> torch.Tensor:
        """Extract chromatic aberration features"""
        # Convert to YCbCr for better CA detection
        ycbcr = self.rgb_to_ycbcr(x)
        
        cb = ycbcr[:, 1:2]  # Blue chroma
        cr = ycbcr[:, 2:3]  # Red chroma
        
        # Detect edges using Sobel operator
        sobel_x = torch.tensor([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=torch.float32).view(1, 1, 3, 3)
        sobel_y = torch.tensor([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=torch.float32).view(1, 1, 3, 3)
        
        if x.is_cuda:
            sobel_x = sobel_x.cuda()
            sobel_y = sobel_y.cuda()
        
        # Compute edge gradients
        cb_grad_x = F.conv2d(cb, sobel_x, padding=1)
        cb_grad_y = F.conv2d(cb, sobel_y, padding=1)
        cr_grad_x = F.conv2d(cr, sobel_x, padding=1)
        cr_grad_y = F.conv2d(cr, sobel_y, padding=1)
        
        # Compute chromatic aberration as difference in edge positions
        ca_magnitude = torch.sqrt((cb_grad_x - cr_grad_x)**2 + (cb_grad_y - cr_grad_y)**2)
        
        # Global pooling to get feature vector
        ca_features = F.adaptive_avg_pool2d(ca_magnitude, (8, 8)).flatten(1)
        
        return ca_features
    
    def extract_skin_tone_features(self, x: torch.Tensor) -> torch.Tensor:
        """Extract skin tone consistency features"""
        # Convert to YCbCr
        ycbcr = self.rgb_to_ycbcr(x)
        cb = ycbcr[:, 1:2]
        cr = ycbcr[:, 2:3]
        
        # Define skin tone region in CbCr space
        # Typical skin tones: Cb in [77, 127], Cr in [133, 173]
        skin_mask = ((cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173)).float()
        
        # Compute skin tone variance
        skin_cb = cb * skin_mask
        skin_cr = cr * skin_mask
        
        skin_variance = torch.stack([
            torch.var(skin_cb.view(skin_cb.shape[0], -1), dim=1),
            torch.var(skin_cr.view(skin_cr.shape[0], -1), dim=1)
        ], dim=1)
        
        return skin_variance
    
    def rgb_to_lab(self, rgb: torch.Tensor) -> torch.Tensor:
        """Convert RGB to Lab color space (simplified version)"""
        # This is a simplified conversion - in practice, you'd use proper color space conversion
        # For now, we'll use a linear approximation
        r, g, b = rgb[:, 0:1], rgb[:, 1:2], rgb[:, 2:3]
        
        # Simple linear transformation (not accurate Lab conversion)
        l = 0.299 * r + 0.587 * g + 0.114 * b
        a = r - g
        b = g - b
        
        return torch.cat([l, a, b], dim=1)
    
    def rgb_to_ycbcr(self, rgb: torch.Tensor) -> torch.Tensor:
        """Convert RGB to YCbCr color space"""
        r, g, b = rgb[:, 0:1], rgb[:, 1:2], rgb[:, 2:3]
        
        y = 0.299 * r + 0.587 * g + 0.114 * b
        cb = 0.564 * (b - y) + 0.5
        cr = 0.713 * (r - y) + 0.5
        
        return torch.cat([y, cb, cr], dim=1)
    
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Extract color-physics features"""
        # Extract different types of color features
        illum_features = self.extract_illuminant_features(x)
        ca_features = self.extract_chromatic_aberration_features(x)
        skin_features = self.extract_skin_tone_features(x)
        
        # Concatenate all features
        all_features = torch.cat([illum_features, ca_features, skin_features], dim=1)
        
        # Adjust feature dimension if needed
        if all_features.shape[1] != 256:
            # Pad or truncate to expected dimension
            if all_features.shape[1] < 256:
                padding = torch.zeros(all_features.shape[0], 256 - all_features.shape[1], 
                                    device=all_features.device)
                all_features = torch.cat([all_features, padding], dim=1)
            else:
                all_features = all_features[:, :256]
        
        # Process through MLP
        output = self.feature_extractor(all_features)
        return output


class TemporalBranch(nn.Module):
    """Temporal analysis branch for video sequences"""
    
    def __init__(self, input_dim: int = 512, sequence_length: int = 16, out_dim: int = 128):
        super().__init__()
        self.sequence_length = sequence_length
        
        # LSTM for temporal modeling
        self.lstm = nn.LSTM(input_dim, 256, num_layers=2, batch_first=True, dropout=0.3)
        
        # Attention mechanism
        self.attention = nn.MultiheadAttention(256, num_heads=8, batch_first=True)
        
        # Final projection
        self.projection = nn.Sequential(
            nn.Linear(256, out_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3)
        )
        
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Process temporal sequence"""
        # x shape: (B, T, D) where T is sequence length, D is feature dimension
        
        # LSTM processing
        lstm_out, (hidden, cell) = self.lstm(x)
        
        # Self-attention
        attn_out, _ = self.attention(lstm_out, lstm_out, lstm_out)
        
        # Global average pooling over time
        pooled = attn_out.mean(dim=1)
        
        # Final projection
        output = self.projection(pooled)
        return output


class FusionModel(nn.Module):
    """Main fusion model combining all branches"""
    
    def __init__(self, 
                 img_dim: int = 512,
                 freq_dim: int = 128, 
                 color_dim: int = 64,
                 temporal_dim: int = 128,
                 use_temporal: bool = False):
        super().__init__()
        
        self.use_temporal = use_temporal
        
        # Initialize branches
        self.image_branch = ImageBackbone(out_dim=img_dim)
        self.frequency_branch = FrequencyBranch(out_dim=freq_dim)
        self.color_branch = ColorPhysicsBranch(out_dim=color_dim)
        
        if use_temporal:
            self.temporal_branch = TemporalBranch(out_dim=temporal_dim)
        
        # Fusion head
        fusion_input_dim = img_dim + freq_dim + color_dim
        if use_temporal:
            fusion_input_dim += temporal_dim
            
        self.fusion_head = nn.Sequential(
            nn.Linear(fusion_input_dim, 1024),
            nn.ReLU(inplace=True),
            nn.Dropout(0.4),
            nn.Linear(1024, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(256, 1)  # Binary classification
        )
        
        # Uncertainty estimation head
        self.uncertainty_head = nn.Sequential(
            nn.Linear(fusion_input_dim, 256),
            nn.ReLU(inplace=True),
            nn.Linear(256, 1),
            nn.Sigmoid()  # Uncertainty score 0-1
        )
        
    def forward(self, 
                img: torch.Tensor, 
                temporal_features: Optional[torch.Tensor] = None) -> Dict[str, torch.Tensor]:
        """Forward pass through all branches"""
        
        # Extract features from each branch
        img_features = self.image_branch(img)
        freq_features = self.frequency_branch(img)
        color_features = self.color_branch(img)
        
        # Combine features
        features = [img_features, freq_features, color_features]
        
        if self.use_temporal and temporal_features is not None:
            temp_features = self.temporal_branch(temporal_features)
            features.append(temp_features)
        
        # Concatenate all features
        fused_features = torch.cat(features, dim=1)
        
        # Get predictions
        authenticity_logit = self.fusion_head(fused_features).squeeze(1)
        uncertainty = self.uncertainty_head(fused_features).squeeze(1)
        
        # Convert logit to probability
        authenticity_prob = torch.sigmoid(authenticity_logit)
        
        return {
            'authenticity_logit': authenticity_logit,
            'authenticity_prob': authenticity_prob,
            'uncertainty': uncertainty,
            'features': {
                'image': img_features,
                'frequency': freq_features,
                'color': color_features
            }
        }


class EnsembleModel(nn.Module):
    """Ensemble of multiple fusion models for improved robustness"""
    
    def __init__(self, num_models: int = 3, **model_kwargs):
        super().__init__()
        self.num_models = num_models
        
        # Create ensemble of models
        self.models = nn.ModuleList([
            FusionModel(**model_kwargs) for _ in range(num_models)
        ])
        
    def forward(self, img: torch.Tensor, temporal_features: Optional[torch.Tensor] = None) -> Dict[str, torch.Tensor]:
        """Forward pass through ensemble"""
        outputs = []
        
        for model in self.models:
            output = model(img, temporal_features)
            outputs.append(output)
        
        # Average predictions across ensemble
        avg_logit = torch.stack([out['authenticity_logit'] for out in outputs]).mean(dim=0)
        avg_prob = torch.stack([out['authenticity_prob'] for out in outputs]).mean(dim=0)
        avg_uncertainty = torch.stack([out['uncertainty'] for out in outputs]).mean(dim=0)
        
        # Compute ensemble uncertainty (variance across models)
        prob_variance = torch.stack([out['authenticity_prob'] for out in outputs]).var(dim=0)
        total_uncertainty = avg_uncertainty + prob_variance
        
        return {
            'authenticity_logit': avg_logit,
            'authenticity_prob': avg_prob,
            'uncertainty': total_uncertainty,
            'ensemble_variance': prob_variance,
            'individual_outputs': outputs
        }


if __name__ == "__main__":
    # Test the model architecture
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    # Create model
    model = FusionModel(use_temporal=False).to(device)
    
    # Test with dummy input
    batch_size = 4
    img = torch.randn(batch_size, 3, 224, 224).to(device)
    
    # Forward pass
    output = model(img)
    
    print("Model architecture test:")
    print(f"Input shape: {img.shape}")
    print(f"Authenticity logit shape: {output['authenticity_logit'].shape}")
    print(f"Authenticity prob shape: {output['authenticity_prob'].shape}")
    print(f"Uncertainty shape: {output['uncertainty'].shape}")
    
    # Test ensemble
    ensemble = EnsembleModel(num_models=3, use_temporal=False).to(device)
    ensemble_output = ensemble(img)
    
    print(f"\nEnsemble output:")
    print(f"Average prob shape: {ensemble_output['authenticity_prob'].shape}")
    print(f"Ensemble variance shape: {ensemble_output['ensemble_variance'].shape}")
