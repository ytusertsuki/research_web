# src/predict.py

import torch
from transformers import BertTokenizer
from src.bert_model_def import BertForMultiLabelEmotion
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from download_model import ensure_model_exists

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

_model = None

def get_model():
    global _model
    if _model is None:
        model_path = ensure_model_exists("ai_model/bert_emotion.pth")
        _model = BertForMultiLabelEmotion()
        state_dict = torch.load(model_path, map_location="cpu")
        _model.load_state_dict(state_dict)
        _model.eval()
    return _model
# 1. 推論用クラスとしてまとめる
class EmotionPredictor:
    def __init__(self, model_path="bert_emotion_model.pth"):
        model_path = ensure_model_exists(model_path)
        self.tokenizer = BertTokenizer.from_pretrained("cl-tohoku/bert-base-japanese")
        self.model = BertForMultiLabelEmotion()
        state_dict = torch.load(model_path, map_location=device)
        self.model.load_state_dict(state_dict)
        self.model.to(device)
        self.model.eval()
        self.emotion_labels = [
            "joy", "trust", "fear", "surprise",
            "sadness", "disgust", "anger", "anticipation"
        ]

    def predict(self, text):
        inputs = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=128)
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.no_grad():
            logits = self.model(**inputs)
            probs = torch.sigmoid(logits).cpu().numpy()[0]

        return list(zip(self.emotion_labels, probs))
