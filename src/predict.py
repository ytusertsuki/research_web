# src/predict.py
import os
import gdown
import torch
from transformers import BertTokenizer
from src.bert_model_def import BertForMultiLabelEmotion
import requests

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

class EmotionPredictor:
    def __init__(self, model_path="bert_emotion_model.pth", gdrive_id=None):
        self.model_path = model_path
        self.gdrive_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"

        # ① モデルファイルが存在しない場合のみダウンロード
        if not os.path.exists(model_path):
            print("🔽 モデルファイルが存在しません。Google Drive からダウンロード中...")
            self.download_from_gdrive(gdrive_id, model_path)
            print("✅ モデルを保存しました:", model_path)

        # ② モデル読み込み
        self.tokenizer = BertTokenizer.from_pretrained("cl-tohoku/bert-base-japanese")
        self.model = BertForMultiLabelEmotion()
        self.model.load_state_dict(torch.load(model_path, map_location=device))
        self.model.to(device)
        self.model.eval()
        self.emotion_labels = [
            "joy", "trust", "fear", "surprise", "sadness", "disgust", "anger", "anticipation"
        ]

    def download_from_gdrive(self):
            """Google Driveからモデルをダウンロード"""
            url = f"https://drive.google.com/uc?id={self.file_id}"
            gdown.download(url, self.model_path, quiet=False)

            if not os.path.exists(self.model_path):
                raise FileNotFoundError("❌ モデルのダウンロードに失敗しました。URLまたはIDを確認してください。")

            size = os.path.getsize(self.model_path) / (1024 * 1024)
            print(f"✅ モデルダウンロード完了 ({size:.2f} MB): {self.model_path}")

    def predict(self, text):
        """テキストを入力して感情確率を出力"""
        inputs = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=128)
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.no_grad():
            logits = self.model(**inputs)
            probs = torch.sigmoid(logits).cpu().numpy()[0]
        return list(zip(self.emotion_labels, probs))
