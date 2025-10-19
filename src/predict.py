import os
import gdown
import torch
from transformers import BertTokenizer
from src.bert_model_def import BertForMultiLabelEmotion

# GPUが使える場合はGPUを、それ以外はCPUを利用
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")


class EmotionPredictor:
    def __init__(self, model_path="bert_emotion_model.pth"):
        """
        感情推論モデルの初期化クラス。
        ・モデルがローカルにない場合、自動でGoogle Driveからダウンロード
        ・BERT日本語モデルをロードして、推論準備を完了する
        """
        self.model_path = model_path
        # Google Driveの共有ファイルID（事前に共有リンクの「id=」部分を設定）
        self.file_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"

        # --- モデルファイル確認・ダウンロード ---
        if not os.path.exists(self.model_path):
            print("🔽 モデルファイルが存在しません。Google Drive からダウンロード中...")
            self.download_from_gdrive()
        else:
            print(f"✅ モデルファイルが存在します: {self.model_path}")

        # --- BERTモデルとトークナイザーの初期化 ---
        self.tokenizer = BertTokenizer.from_pretrained("cl-tohoku/bert-base-japanese")
        self.model = BertForMultiLabelEmotion()
        self.model.load_state_dict(torch.load(self.model_path, map_location=device))
        self.model.to(device)
        self.model.eval()

        # 感情ラベル一覧（出力順）
        self.emotion_labels = [
            "joy", "trust", "fear", "surprise",
            "sadness", "disgust", "anger", "anticipation"
        ]

    def download_from_gdrive(self):
        """
        Google Drive からモデルファイルをダウンロード。
        """
        url = f"https://drive.google.com/uc?id={self.file_id}"
        gdown.download(url, self.model_path, quiet=False)

        if not os.path.exists(self.model_path):
            raise FileNotFoundError("❌ モデルのダウンロードに失敗しました。Google Driveのリンクを確認してください。")

        size = os.path.getsize(self.model_path) / (1024 * 1024)
        print(f"✅ モデルダウンロード完了 ({size:.2f} MB): {self.model_path}")

    def predict(self, text):
        """
        テキストを入力して感情の確率分布を出力。
        例: [("joy", 0.83), ("sadness", 0.12), ...]
        """
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=128
        )
        inputs = {k: v.to(device) for k, v in inputs.items()}

        with torch.no_grad():
            logits = self.model(**inputs)
            probs = torch.sigmoid(logits).cpu().numpy()[0]

        return list(zip(self.emotion_labels, probs))