# Deepfake Detection Pipeline

A comprehensive ML pipeline for detecting deepfake images and videos using multi-branch ensemble architecture.

## Quick Start

```bash
pip install -r requirements.txt
python models.py  # Test model architecture
python data_loading.py  # Test data pipeline
python training.py  # Test training components
```

## Files

- `models.py` - Core model architecture (FusionModel, EnsembleModel)
- `data_loading.py` - Data loading and augmentation pipeline
- `training.py` - Training loop with multi-loss objectives
- `requirements.txt` - Dependencies

## Usage

```python
from models import FusionModel
from training import MultiLossTrainer
from data_loading import DataModule

# Initialize and train model
model = FusionModel(use_temporal=False)
# ... training code
```
