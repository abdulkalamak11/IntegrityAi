"""
Data Loading and Augmentation Pipeline for Deepfake Detection
Handles multiple datasets, advanced augmentations, and adversarial augmentation
"""

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as transforms
import albumentations as A
from albumentations.pytorch import ToTensorV2
import cv2
import numpy as np
import os
import json
from PIL import Image
import random
from typing import Dict, List, Tuple, Optional, Union
import pandas as pd
from pathlib import Path
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DeepfakeDataset(Dataset):
    """Dataset class for deepfake detection with multiple data sources"""
    
    def __init__(self, 
                 data_dir: str,
                 metadata_file: str,
                 image_size: int = 224,
                 mode: str = 'train',
                 use_augmentation: bool = True,
                 temporal_length: int = 16):
        """
        Args:
            data_dir: Root directory containing images/videos
            metadata_file: JSON/CSV file with metadata (paths, labels, methods)
            image_size: Target image size for training
            mode: 'train', 'val', or 'test'
            use_augmentation: Whether to apply data augmentation
            temporal_length: Number of frames for temporal sequences
        """
        self.data_dir = Path(data_dir)
        self.image_size = image_size
        self.mode = mode
        self.use_augmentation = use_augmentation
        self.temporal_length = temporal_length
        
        # Load metadata
        self.metadata = self._load_metadata(metadata_file)
        
        # Setup transforms
        self.transform = self._get_transforms()
        
        logger.info(f"Loaded {len(self.metadata)} samples for {mode} mode")
    
    def _load_metadata(self, metadata_file: str) -> List[Dict]:
        """Load dataset metadata from file"""
        metadata_path = Path(metadata_file)
        
        if metadata_path.suffix == '.json':
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
        elif metadata_path.suffix == '.csv':
            df = pd.read_csv(metadata_path)
            metadata = df.to_dict('records')
        else:
            raise ValueError(f"Unsupported metadata format: {metadata_path.suffix}")
        
        return metadata
    
    def _get_transforms(self) -> A.Compose:
        """Get augmentation transforms based on mode"""
        if self.mode == 'train' and self.use_augmentation:
            return A.Compose([
                # Geometric augmentations
                A.HorizontalFlip(p=0.5),
                A.Rotate(limit=10, p=0.3),
                A.RandomResizedCrop(self.image_size, self.image_size, scale=(0.8, 1.0), p=0.5),
                A.ShiftScaleRotate(shift_limit=0.1, scale_limit=0.1, rotate_limit=10, p=0.3),
                
                # Color augmentations
                A.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.1, p=0.5),
                A.RandomBrightnessContrast(brightness_limit=0.2, contrast_limit=0.2, p=0.5),
                A.HueSaturationValue(hue_shift_limit=20, sat_shift_limit=30, val_shift_limit=20, p=0.3),
                
                # Noise and blur augmentations
                A.GaussNoise(var_limit=(10.0, 50.0), p=0.3),
                A.GaussianBlur(blur_limit=(3, 7), p=0.2),
                A.MotionBlur(blur_limit=7, p=0.2),
                
                # Compression and quality augmentations (important for deepfake detection)
                A.ImageCompression(quality_lower=60, quality_upper=100, p=0.4),
                A.Downscale(scale_min=0.5, scale_max=0.9, p=0.3),
                
                # Social media style augmentations
                A.RandomGamma(gamma_limit=(80, 120), p=0.3),
                A.CLAHE(clip_limit=4.0, tile_grid_size=(8, 8), p=0.2),
                
                # Normalization
                A.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
                ToTensorV2()
            ])
        else:
            # Validation/test transforms (minimal augmentation)
            return A.Compose([
                A.Resize(self.image_size, self.image_size),
                A.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
                ToTensorV2()
            ])
    
    def _load_image(self, image_path: str) -> np.ndarray:
        """Load image from path"""
        full_path = self.data_dir / image_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"Image not found: {full_path}")
        
        # Load image
        image = cv2.imread(str(full_path))
        if image is None:
            raise ValueError(f"Could not load image: {full_path}")
        
        # Convert BGR to RGB
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return image
    
    def _load_video_frames(self, video_path: str, num_frames: int = None) -> List[np.ndarray]:
        """Load frames from video file"""
        full_path = self.data_dir / video_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"Video not found: {full_path}")
        
        cap = cv2.VideoCapture(str(full_path))
        frames = []
        
        if num_frames is None:
            num_frames = self.temporal_length
        
        # Get total frame count
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # Sample frames evenly
        if total_frames >= num_frames:
            frame_indices = np.linspace(0, total_frames - 1, num_frames, dtype=int)
        else:
            # Repeat frames if video is shorter than required
            frame_indices = np.tile(np.arange(total_frames), 
                                  (num_frames // total_frames + 1))[:num_frames]
        
        for frame_idx in frame_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            
            if ret:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append(frame)
            else:
                # If frame read fails, duplicate last frame
                if frames:
                    frames.append(frames[-1].copy())
                else:
                    # Create black frame if no frames available
                    frames.append(np.zeros((224, 224, 3), dtype=np.uint8))
        
        cap.release()
        return frames
    
    def __len__(self) -> int:
        return len(self.metadata)
    
    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        """Get a single sample"""
        sample = self.metadata[idx]
        
        # Load image or video frames
        if sample.get('type') == 'video':
            frames = self._load_video_frames(sample['path'])
            # Use first frame for image-based models
            image = frames[0]
            temporal_frames = frames
        else:
            image = self._load_image(sample['path'])
            temporal_frames = None
        
        # Apply transforms
        if self.transform:
            transformed = self.transform(image=image)
            image = transformed['image']
        
        # Prepare labels
        label = torch.tensor(sample['label'], dtype=torch.float32)
        
        # Prepare metadata
        metadata = {
            'path': sample['path'],
            'method': sample.get('method', 'unknown'),
            'source_id': sample.get('source_id', 'unknown'),
            'artifact_tags': sample.get('artifact_tags', [])
        }
        
        result = {
            'image': image,
            'label': label,
            'metadata': metadata
        }
        
        # Add temporal data if available
        if temporal_frames is not None:
            # Apply transforms to all frames
            temporal_tensors = []
            for frame in temporal_frames:
                transformed = self.transform(image=frame)
                temporal_tensors.append(transformed['image'])
            
            result['temporal_frames'] = torch.stack(temporal_tensors)
        
        return result


class AdversarialAugmentation:
    """Adversarial augmentation using generative models"""
    
    def __init__(self, 
                 stylegan_path: str = None,
                 diffusion_path: str = None,
                 device: str = 'cuda'):
        self.device = device
        self.stylegan_model = None
        self.diffusion_model = None
        
        # Load generative models if paths provided
        if stylegan_path and os.path.exists(stylegan_path):
            self._load_stylegan(stylegan_path)
        
        if diffusion_path and os.path.exists(diffusion_path):
            self._load_diffusion(diffusion_path)
    
    def _load_stylegan(self, model_path: str):
        """Load StyleGAN model for adversarial augmentation"""
        # This would load a pre-trained StyleGAN model
        # Implementation depends on specific StyleGAN version
        logger.info(f"Loading StyleGAN from {model_path}")
        # Placeholder - would implement actual loading
        pass
    
    def _load_diffusion(self, model_path: str):
        """Load diffusion model for adversarial augmentation"""
        # This would load a pre-trained diffusion model
        logger.info(f"Loading diffusion model from {model_path}")
        # Placeholder - would implement actual loading
        pass
    
    def generate_adversarial_samples(self, 
                                   real_images: torch.Tensor, 
                                   num_samples: int = 10) -> torch.Tensor:
        """Generate adversarial samples using generative models"""
        batch_size = real_images.shape[0]
        
        # Mix real and generated samples
        adversarial_samples = []
        
        for i in range(min(num_samples, batch_size)):
            # Randomly choose augmentation method
            method = random.choice(['stylegan', 'diffusion', 'composite'])
            
            if method == 'stylegan' and self.stylegan_model:
                # Generate using StyleGAN
                fake_sample = self._generate_stylegan_sample()
                adversarial_samples.append(fake_sample)
            elif method == 'diffusion' and self.diffusion_model:
                # Generate using diffusion model
                fake_sample = self._generate_diffusion_sample()
                adversarial_samples.append(fake_sample)
            else:
                # Create composite (mix real and generated)
                fake_sample = self._create_composite_sample(real_images[i])
                adversarial_samples.append(fake_sample)
        
        return torch.stack(adversarial_samples)
    
    def _generate_stylegan_sample(self) -> torch.Tensor:
        """Generate sample using StyleGAN"""
        # Placeholder implementation
        return torch.randn(3, 224, 224)
    
    def _generate_diffusion_sample(self) -> torch.Tensor:
        """Generate sample using diffusion model"""
        # Placeholder implementation
        return torch.randn(3, 224, 224)
    
    def _create_composite_sample(self, real_image: torch.Tensor) -> torch.Tensor:
        """Create composite sample mixing real and generated content"""
        # Simple composite: add noise and slight modifications
        noise = torch.randn_like(real_image) * 0.1
        composite = real_image + noise
        composite = torch.clamp(composite, 0, 1)
        return composite


class DataModule:
    """Complete data module for training and evaluation"""
    
    def __init__(self,
                 train_data_dir: str,
                 val_data_dir: str,
                 test_data_dir: str,
                 train_metadata: str,
                 val_metadata: str,
                 test_metadata: str,
                 batch_size: int = 32,
                 num_workers: int = 4,
                 image_size: int = 224,
                 temporal_length: int = 16,
                 use_adversarial_aug: bool = False):
        
        self.batch_size = batch_size
        self.num_workers = num_workers
        self.image_size = image_size
        self.temporal_length = temporal_length
        
        # Initialize datasets
        self.train_dataset = DeepfakeDataset(
            train_data_dir, train_metadata, image_size, 'train', 
            use_augmentation=True, temporal_length=temporal_length
        )
        
        self.val_dataset = DeepfakeDataset(
            val_data_dir, val_metadata, image_size, 'val',
            use_augmentation=False, temporal_length=temporal_length
        )
        
        self.test_dataset = DeepfakeDataset(
            test_data_dir, test_metadata, image_size, 'test',
            use_augmentation=False, temporal_length=temporal_length
        )
        
        # Initialize adversarial augmentation if requested
        self.adversarial_aug = None
        if use_adversarial_aug:
            self.adversarial_aug = AdversarialAugmentation()
    
    def get_dataloaders(self) -> Tuple[DataLoader, DataLoader, DataLoader]:
        """Get train, validation, and test dataloaders"""
        
        train_loader = DataLoader(
            self.train_dataset,
            batch_size=self.batch_size,
            shuffle=True,
            num_workers=self.num_workers,
            pin_memory=True,
            drop_last=True
        )
        
        val_loader = DataLoader(
            self.val_dataset,
            batch_size=self.batch_size,
            shuffle=False,
            num_workers=self.num_workers,
            pin_memory=True
        )
        
        test_loader = DataLoader(
            self.test_dataset,
            batch_size=self.batch_size,
            shuffle=False,
            num_workers=self.num_workers,
            pin_memory=True
        )
        
        return train_loader, val_loader, test_loader
    
    def create_sample_metadata(self, 
                            data_dir: str, 
                            output_file: str,
                            real_ratio: float = 0.5):
        """Create sample metadata file for testing"""
        
        data_path = Path(data_dir)
        metadata = []
        
        # Find all image files
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff'}
        image_files = []
        
        for ext in image_extensions:
            image_files.extend(data_path.glob(f'**/*{ext}'))
            image_files.extend(data_path.glob(f'**/*{ext.upper()}'))
        
        # Create metadata entries
        for i, img_path in enumerate(image_files[:100]):  # Limit to 100 samples for demo
            relative_path = str(img_path.relative_to(data_path))
            
            # Randomly assign labels (50% real, 50% fake)
            label = 0 if random.random() < real_ratio else 1
            
            metadata.append({
                'path': relative_path,
                'label': label,
                'method': 'real' if label == 0 else random.choice(['faceswap', 'deepfake', 'gan']),
                'source_id': f'source_{i % 10}',
                'artifact_tags': ['high_quality'] if label == 0 else ['compressed', 'low_res'],
                'type': 'image'
            })
        
        # Save metadata
        with open(output_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Created sample metadata with {len(metadata)} samples")


def create_sample_datasets():
    """Create sample datasets for testing"""
    
    # Create sample data directories
    os.makedirs('data/train', exist_ok=True)
    os.makedirs('data/val', exist_ok=True)
    os.makedirs('data/test', exist_ok=True)
    
    # Initialize data module
    data_module = DataModule(
        train_data_dir='data/train',
        val_data_dir='data/val', 
        test_data_dir='data/test',
        train_metadata='data/train_metadata.json',
        val_metadata='data/val_metadata.json',
        test_metadata='data/test_metadata.json',
        batch_size=8,
        num_workers=2
    )
    
    # Create sample metadata files
    data_module.create_sample_metadata('data/train', 'data/train_metadata.json')
    data_module.create_sample_metadata('data/val', 'data/val_metadata.json')
    data_module.create_sample_metadata('data/test', 'data/test_metadata.json')
    
    logger.info("Sample datasets created successfully")


if __name__ == "__main__":
    # Test the data loading pipeline
    create_sample_datasets()
    
    # Test dataset loading
    dataset = DeepfakeDataset(
        data_dir='data/train',
        metadata_file='data/train_metadata.json',
        image_size=224,
        mode='train'
    )
    
    print(f"Dataset size: {len(dataset)}")
    
    # Test single sample
    if len(dataset) > 0:
        sample = dataset[0]
        print(f"Sample keys: {sample.keys()}")
        print(f"Image shape: {sample['image'].shape}")
        print(f"Label: {sample['label']}")
        print(f"Metadata: {sample['metadata']}")
    
    # Test dataloader
    dataloader = DataLoader(dataset, batch_size=4, shuffle=True)
    
    for batch in dataloader:
        print(f"Batch image shape: {batch['image'].shape}")
        print(f"Batch labels: {batch['label']}")
        break
