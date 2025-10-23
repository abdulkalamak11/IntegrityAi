"""
Training Loop with Multi-Loss Objectives for Deepfake Detection
Implements advanced training strategies including illuminant consistency loss,
adversarial training, and uncertainty estimation
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.optim as optim
from torch.utils.tensorboard import SummaryWriter
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
from tqdm import tqdm
import wandb
import os
from pathlib import Path
import json
from sklearn.metrics import roc_auc_score, precision_recall_curve, average_precision_score
import matplotlib.pyplot as plt
import seaborn as sns

from models import FusionModel, EnsembleModel
from data_loading import DataModule, AdversarialAugmentation

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MultiLossTrainer:
    """Advanced trainer with multiple loss objectives"""
    
    def __init__(self,
                 model: nn.Module,
                 train_loader,
                 val_loader,
                 test_loader,
                 device: str = 'cuda',
                 learning_rate: float = 1e-4,
                 weight_decay: float = 1e-4,
                 use_wandb: bool = False,
                 experiment_name: str = 'deepfake_detection',
                 save_dir: str = 'checkpoints'):
        
        self.model = model.to(device)
        self.train_loader = train_loader
        self.val_loader = val_loader
        self.test_loader = test_loader
        self.device = device
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(exist_ok=True)
        
        # Initialize optimizer
        self.optimizer = optim.AdamW(
            self.model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay
        )
        
        # Learning rate scheduler
        self.scheduler = optim.lr_scheduler.CosineAnnealingLR(
            self.optimizer, T_max=100, eta_min=1e-6
        )
        
        # Loss functions
        self.bce_loss = nn.BCEWithLogitsLoss()
        self.mse_loss = nn.MSELoss()
        
        # Training state
        self.current_epoch = 0
        self.best_val_auc = 0.0
        self.train_losses = []
        self.val_losses = []
        self.val_aucs = []
        
        # Setup logging
        self.writer = SummaryWriter(f'runs/{experiment_name}')
        
        if use_wandb:
            wandb.init(
                project='deepfake-detection',
                name=experiment_name,
                config={
                    'learning_rate': learning_rate,
                    'weight_decay': weight_decay,
                    'batch_size': train_loader.batch_size,
                    'model_type': type(model).__name__
                }
            )
        
        self.use_wandb = use_wandb
        
        # Loss weights
        self.loss_weights = {
            'bce': 1.0,
            'illuminant_consistency': 0.1,
            'patch_consistency': 0.05,
            'uncertainty_calibration': 0.1,
            'adversarial': 0.2
        }
    
    def illuminant_consistency_loss(self, 
                                  color_features: torch.Tensor, 
                                  labels: torch.Tensor) -> torch.Tensor:
        """
        Illuminant consistency loss - penalizes inconsistent illuminant estimates
        for real images, encourages inconsistency for fake images
        """
        # This is a simplified version - in practice, you'd compute actual illuminant estimates
        # For now, we'll use the color features as a proxy
        
        # Compute illuminant variance across batch
        illum_variance = torch.var(color_features, dim=0).mean()
        
        # For real images (label=0), we want low variance (consistent illuminant)
        # For fake images (label=1), we want high variance (inconsistent illuminant)
        real_mask = (labels == 0).float()
        fake_mask = (labels == 1).float()
        
        # Loss for real images: encourage low variance
        real_loss = real_mask * illum_variance
        
        # Loss for fake images: encourage high variance (invert the signal)
        fake_loss = fake_mask * (1.0 - illum_variance)
        
        total_loss = real_loss.mean() + fake_loss.mean()
        return total_loss
    
    def patch_consistency_loss(self, 
                              global_logits: torch.Tensor,
                              patch_logits: torch.Tensor) -> torch.Tensor:
        """
        Patch consistency loss - ensures global and patch predictions are consistent
        """
        # Compute MSE between global and patch predictions
        consistency_loss = self.mse_loss(global_logits, patch_logits.mean(dim=1))
        return consistency_loss
    
    def uncertainty_calibration_loss(self, 
                                   predictions: torch.Tensor,
                                   uncertainties: torch.Tensor,
                                   labels: torch.Tensor) -> torch.Tensor:
        """
        Uncertainty calibration loss - encourages high uncertainty for wrong predictions
        """
        # Convert predictions to probabilities
        probs = torch.sigmoid(predictions)
        
        # Compute prediction errors
        errors = torch.abs(probs - labels)
        
        # Uncertainty should be high when errors are high
        calibration_loss = self.mse_loss(uncertainties, errors)
        return calibration_loss
    
    def adversarial_loss(self, 
                        real_images: torch.Tensor,
                        fake_images: torch.Tensor) -> torch.Tensor:
        """
        Adversarial loss - encourages model to be robust to adversarial examples
        """
        # Get predictions for real and fake images
        real_output = self.model(real_images)
        fake_output = self.model(fake_images)
        
        # Real images should be classified as real (low probability of being fake)
        real_loss = F.binary_cross_entropy_with_logits(
            real_output['authenticity_logit'], 
            torch.zeros_like(real_output['authenticity_logit'])
        )
        
        # Fake images should be classified as fake (high probability of being fake)
        fake_loss = F.binary_cross_entropy_with_logits(
            fake_output['authenticity_logit'],
            torch.ones_like(fake_output['authenticity_logit'])
        )
        
        return real_loss + fake_loss
    
    def compute_total_loss(self, 
                          batch: Dict[str, torch.Tensor],
                          adversarial_images: Optional[torch.Tensor] = None) -> Dict[str, torch.Tensor]:
        """Compute total loss with all components"""
        
        images = batch['image'].to(self.device)
        labels = batch['label'].to(self.device)
        
        # Forward pass
        outputs = self.model(images)
        
        # Primary BCE loss
        bce_loss = self.bce_loss(outputs['authenticity_logit'], labels)
        
        # Illuminant consistency loss
        illum_loss = self.illuminant_consistency_loss(
            outputs['features']['color'], labels
        )
        
        # Uncertainty calibration loss
        uncertainty_loss = self.uncertainty_calibration_loss(
            outputs['authenticity_logit'],
            outputs['uncertainty'],
            labels
        )
        
        # Adversarial loss (if adversarial images provided)
        adv_loss = torch.tensor(0.0, device=self.device)
        if adversarial_images is not None:
            adv_loss = self.adversarial_loss(images, adversarial_images)
        
        # Total loss
        total_loss = (
            self.loss_weights['bce'] * bce_loss +
            self.loss_weights['illuminant_consistency'] * illum_loss +
            self.loss_weights['uncertainty_calibration'] * uncertainty_loss +
            self.loss_weights['adversarial'] * adv_loss
        )
        
        return {
            'total_loss': total_loss,
            'bce_loss': bce_loss,
            'illuminant_loss': illum_loss,
            'uncertainty_loss': uncertainty_loss,
            'adversarial_loss': adv_loss
        }
    
    def train_epoch(self, adversarial_aug: Optional[AdversarialAugmentation] = None) -> Dict[str, float]:
        """Train for one epoch"""
        self.model.train()
        
        total_losses = {
            'total_loss': 0.0,
            'bce_loss': 0.0,
            'illuminant_loss': 0.0,
            'uncertainty_loss': 0.0,
            'adversarial_loss': 0.0
        }
        
        num_batches = 0
        
        pbar = tqdm(self.train_loader, desc=f'Epoch {self.current_epoch}')
        
        for batch in pbar:
            self.optimizer.zero_grad()
            
            # Generate adversarial samples if augmentation is available
            adversarial_images = None
            if adversarial_aug is not None and np.random.random() < 0.3:  # 30% chance
                adversarial_images = adversarial_aug.generate_adversarial_samples(
                    batch['image'], num_samples=batch['image'].shape[0]
                ).to(self.device)
            
            # Compute losses
            losses = self.compute_total_loss(batch, adversarial_images)
            
            # Backward pass
            losses['total_loss'].backward()
            
            # Gradient clipping
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            
            self.optimizer.step()
            
            # Update running losses
            for key, value in losses.items():
                total_losses[key] += value.item()
            num_batches += 1
            
            # Update progress bar
            pbar.set_postfix({
                'loss': f"{losses['total_loss'].item():.4f}",
                'bce': f"{losses['bce_loss'].item():.4f}",
                'illum': f"{losses['illuminant_loss'].item():.4f}"
            })
        
        # Average losses
        avg_losses = {key: value / num_batches for key, value in total_losses.items()}
        
        return avg_losses
    
    def validate_epoch(self) -> Dict[str, float]:
        """Validate for one epoch"""
        self.model.eval()
        
        total_losses = {
            'total_loss': 0.0,
            'bce_loss': 0.0,
            'illuminant_loss': 0.0,
            'uncertainty_loss': 0.0
        }
        
        all_predictions = []
        all_labels = []
        all_uncertainties = []
        
        with torch.no_grad():
            for batch in tqdm(self.val_loader, desc='Validation'):
                images = batch['image'].to(self.device)
                labels = batch['label'].to(self.device)
                
                # Forward pass
                outputs = self.model(images)
                
                # Compute losses (without adversarial loss for validation)
                losses = self.compute_total_loss(batch)
                
                # Update running losses
                for key, value in losses.items():
                    if key != 'adversarial_loss':
                        total_losses[key] += value.item()
                
                # Collect predictions
                probs = torch.sigmoid(outputs['authenticity_logit'])
                all_predictions.extend(probs.cpu().numpy())
                all_labels.extend(labels.cpu().numpy())
                all_uncertainties.extend(outputs['uncertainty'].cpu().numpy())
        
        # Average losses
        num_batches = len(self.val_loader)
        avg_losses = {key: value / num_batches for key, value in total_losses.items()}
        
        # Compute metrics
        auc_score = roc_auc_score(all_labels, all_predictions)
        avg_losses['auc'] = auc_score
        
        # Compute uncertainty correlation
        uncertainty_corr = np.corrcoef(
            np.abs(np.array(all_predictions) - np.array(all_labels)),
            all_uncertainties
        )[0, 1]
        avg_losses['uncertainty_correlation'] = uncertainty_corr
        
        return avg_losses
    
    def train(self, 
              num_epochs: int = 100,
              early_stopping_patience: int = 10,
              adversarial_aug: Optional[AdversarialAugmentation] = None):
        """Main training loop"""
        
        logger.info(f"Starting training for {num_epochs} epochs")
        
        patience_counter = 0
        
        for epoch in range(num_epochs):
            self.current_epoch = epoch
            
            # Training
            train_losses = self.train_epoch(adversarial_aug)
            
            # Validation
            val_losses = self.validate_epoch()
            
            # Update learning rate
            self.scheduler.step()
            
            # Log metrics
            self._log_metrics(train_losses, val_losses, epoch)
            
            # Save best model
            if val_losses['auc'] > self.best_val_auc:
                self.best_val_auc = val_losses['auc']
                self.save_checkpoint(is_best=True)
                patience_counter = 0
            else:
                patience_counter += 1
            
            # Early stopping
            if patience_counter >= early_stopping_patience:
                logger.info(f"Early stopping at epoch {epoch}")
                break
            
            # Save regular checkpoint
            if epoch % 10 == 0:
                self.save_checkpoint(is_best=False)
        
        logger.info(f"Training completed. Best validation AUC: {self.best_val_auc:.4f}")
    
    def _log_metrics(self, train_losses: Dict[str, float], val_losses: Dict[str, float], epoch: int):
        """Log metrics to tensorboard and wandb"""
        
        # Tensorboard logging
        self.writer.add_scalar('Loss/Train_Total', train_losses['total_loss'], epoch)
        self.writer.add_scalar('Loss/Train_BCE', train_losses['bce_loss'], epoch)
        self.writer.add_scalar('Loss/Train_Illuminant', train_losses['illuminant_loss'], epoch)
        
        self.writer.add_scalar('Loss/Val_Total', val_losses['total_loss'], epoch)
        self.writer.add_scalar('Loss/Val_BCE', val_losses['bce_loss'], epoch)
        self.writer.add_scalar('Loss/Val_Illuminant', val_losses['illuminant_loss'], epoch)
        self.writer.add_scalar('Metrics/Val_AUC', val_losses['auc'], epoch)
        self.writer.add_scalar('Metrics/Uncertainty_Correlation', val_losses['uncertainty_correlation'], epoch)
        
        # Wandb logging
        if self.use_wandb:
            wandb.log({
                'epoch': epoch,
                'train_total_loss': train_losses['total_loss'],
                'train_bce_loss': train_losses['bce_loss'],
                'train_illuminant_loss': train_losses['illuminant_loss'],
                'val_total_loss': val_losses['total_loss'],
                'val_bce_loss': val_losses['bce_loss'],
                'val_illuminant_loss': val_losses['illuminant_loss'],
                'val_auc': val_losses['auc'],
                'uncertainty_correlation': val_losses['uncertainty_correlation'],
                'learning_rate': self.optimizer.param_groups[0]['lr']
            })
    
    def save_checkpoint(self, is_best: bool = False):
        """Save model checkpoint"""
        checkpoint = {
            'epoch': self.current_epoch,
            'model_state_dict': self.model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'scheduler_state_dict': self.scheduler.state_dict(),
            'best_val_auc': self.best_val_auc,
            'loss_weights': self.loss_weights
        }
        
        if is_best:
            torch.save(checkpoint, self.save_dir / 'best_model.pth')
            logger.info(f"Saved best model at epoch {self.current_epoch}")
        else:
            torch.save(checkpoint, self.save_dir / f'checkpoint_epoch_{self.current_epoch}.pth')
    
    def load_checkpoint(self, checkpoint_path: str):
        """Load model checkpoint"""
        checkpoint = torch.load(checkpoint_path, map_location=self.device)
        
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.scheduler.load_state_dict(checkpoint['scheduler_state_dict'])
        self.current_epoch = checkpoint['epoch']
        self.best_val_auc = checkpoint['best_val_auc']
        
        logger.info(f"Loaded checkpoint from epoch {self.current_epoch}")
    
    def evaluate(self) -> Dict[str, float]:
        """Evaluate model on test set"""
        self.model.eval()
        
        all_predictions = []
        all_labels = []
        all_uncertainties = []
        all_metadata = []
        
        with torch.no_grad():
            for batch in tqdm(self.test_loader, desc='Testing'):
                images = batch['image'].to(self.device)
                labels = batch['label'].to(self.device)
                
                # Forward pass
                outputs = self.model(images)
                
                # Collect predictions
                probs = torch.sigmoid(outputs['authenticity_logit'])
                all_predictions.extend(probs.cpu().numpy())
                all_labels.extend(labels.cpu().numpy())
                all_uncertainties.extend(outputs['uncertainty'].cpu().numpy())
                all_metadata.extend(batch['metadata'])
        
        # Compute metrics
        auc_score = roc_auc_score(all_labels, all_predictions)
        ap_score = average_precision_score(all_labels, all_predictions)
        
        # Compute EER (Equal Error Rate)
        precision, recall, thresholds = precision_recall_curve(all_labels, all_predictions)
        eer = 1 - precision[np.argmin(np.abs(precision - recall))]
        
        # Compute calibration metrics
        uncertainty_corr = np.corrcoef(
            np.abs(np.array(all_predictions) - np.array(all_labels)),
            all_uncertainties
        )[0, 1]
        
        metrics = {
            'auc': auc_score,
            'average_precision': ap_score,
            'eer': eer,
            'uncertainty_correlation': uncertainty_corr
        }
        
        logger.info(f"Test Results:")
        for key, value in metrics.items():
            logger.info(f"  {key}: {value:.4f}")
        
        return metrics


def create_training_script():
    """Create a complete training script"""
    
    # This would be the main training script
    script_content = '''
#!/usr/bin/env python3
"""
Main training script for deepfake detection
"""

import torch
import argparse
from pathlib import Path

from models import FusionModel, EnsembleModel
from data_loading import DataModule, AdversarialAugmentation
from training import MultiLossTrainer

def main():
    parser = argparse.ArgumentParser(description='Train deepfake detection model')
    parser.add_argument('--train_data_dir', type=str, required=True, help='Training data directory')
    parser.add_argument('--val_data_dir', type=str, required=True, help='Validation data directory')
    parser.add_argument('--test_data_dir', type=str, required=True, help='Test data directory')
    parser.add_argument('--train_metadata', type=str, required=True, help='Training metadata file')
    parser.add_argument('--val_metadata', type=str, required=True, help='Validation metadata file')
    parser.add_argument('--test_metadata', type=str, required=True, help='Test metadata file')
    parser.add_argument('--batch_size', type=int, default=32, help='Batch size')
    parser.add_argument('--num_epochs', type=int, default=100, help='Number of epochs')
    parser.add_argument('--learning_rate', type=float, default=1e-4, help='Learning rate')
    parser.add_argument('--device', type=str, default='cuda', help='Device to use')
    parser.add_argument('--use_ensemble', action='store_true', help='Use ensemble model')
    parser.add_argument('--use_adversarial_aug', action='store_true', help='Use adversarial augmentation')
    parser.add_argument('--experiment_name', type=str, default='deepfake_detection', help='Experiment name')
    
    args = parser.parse_args()
    
    # Setup device
    device = torch.device(args.device if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")
    
    # Initialize data module
    data_module = DataModule(
        train_data_dir=args.train_data_dir,
        val_data_dir=args.val_data_dir,
        test_data_dir=args.test_data_dir,
        train_metadata=args.train_metadata,
        val_metadata=args.val_metadata,
        test_metadata=args.test_metadata,
        batch_size=args.batch_size,
        use_adversarial_aug=args.use_adversarial_aug
    )
    
    train_loader, val_loader, test_loader = data_module.get_dataloaders()
    
    # Initialize model
    if args.use_ensemble:
        model = EnsembleModel(num_models=3, use_temporal=False)
    else:
        model = FusionModel(use_temporal=False)
    
    # Initialize adversarial augmentation
    adversarial_aug = None
    if args.use_adversarial_aug:
        adversarial_aug = AdversarialAugmentation()
    
    # Initialize trainer
    trainer = MultiLossTrainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        test_loader=test_loader,
        device=device,
        learning_rate=args.learning_rate,
        use_wandb=True,
        experiment_name=args.experiment_name
    )
    
    # Train model
    trainer.train(
        num_epochs=args.num_epochs,
        adversarial_aug=adversarial_aug
    )
    
    # Evaluate model
    test_metrics = trainer.evaluate()
    
    # Save final results
    results_path = Path('results') / f'{args.experiment_name}_results.json'
    results_path.parent.mkdir(exist_ok=True)
    
    with open(results_path, 'w') as f:
        json.dump(test_metrics, f, indent=2)
    
    print(f"Training completed. Results saved to {results_path}")

if __name__ == '__main__':
    main()
'''
    
    return script_content


if __name__ == "__main__":
    # Test the training components
    print("Testing training components...")
    
    # Create sample data for testing
    from data_loading import create_sample_datasets
    create_sample_datasets()
    
    # Test trainer initialization
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    
    # Create dummy model and data loaders
    model = FusionModel(use_temporal=False)
    
    # Create dummy data loaders (in practice, you'd use real data)
    from torch.utils.data import DataLoader, TensorDataset
    
    dummy_images = torch.randn(100, 3, 224, 224)
    dummy_labels = torch.randint(0, 2, (100,)).float()
    dummy_dataset = TensorDataset(dummy_images, dummy_labels)
    
    train_loader = DataLoader(dummy_dataset, batch_size=8, shuffle=True)
    val_loader = DataLoader(dummy_dataset, batch_size=8, shuffle=False)
    test_loader = DataLoader(dummy_dataset, batch_size=8, shuffle=False)
    
    # Initialize trainer
    trainer = MultiLossTrainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        test_loader=test_loader,
        device=device,
        use_wandb=False
    )
    
    print("Trainer initialized successfully!")
    print(f"Model parameters: {sum(p.numel() for p in model.parameters()):,}")
    
    # Test loss computation
    dummy_batch = {
        'image': torch.randn(4, 3, 224, 224),
        'label': torch.randint(0, 2, (4,)).float()
    }
    
    losses = trainer.compute_total_loss(dummy_batch)
    print(f"Loss computation test:")
    for key, value in losses.items():
        print(f"  {key}: {value.item():.4f}")
    
    print("Training components test completed!")
