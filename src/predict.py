# src/predict.py
import os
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

    def download_from_gdrive(self, file_id, dest_path):
        """Google DriveのファイルIDを使ってダウンロード"""
        if not file_id:
            raise ValueError("Google Driveのfile_idが指定されていません。")

        # Google DriveのダウンロードURL
        url = f"https://drive.google.com/uc?export=download&id={file_id}"

        # 保存ディレクトリがなければ作成
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)

        response = requests.get(url)
        if response.status_code == 200:
            with open(dest_path, "wb") as f:
                f.write(response.content)
        else:
            raise RuntimeError(f"Google Driveからのダウンロードに失敗しました: {response.status_code}")

    def predict(self, text):
        """テキストを入力して感情確率を出力"""
        inputs = self.tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=128)
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.no_grad():
            logits = self.model(**inputs)
            probs = torch.sigmoid(logits).cpu().numpy()[0]
        return list(zip(self.emotion_labels, probs))
