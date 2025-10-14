import torch
from torch import nn
from transformers import BertModel

class BertForMultiLabelEmotion(nn.Module):
    def __init__(self, pretrained_model_name="cl-tohoku/bert-base-japanese", num_labels=8):
        super().__init__()
        self.bert = BertModel.from_pretrained(pretrained_model_name)
        self.dropout = nn.Dropout(0.3)
        self.classifier = nn.Linear(self.bert.config.hidden_size, num_labels)

    def forward(self, input_ids, attention_mask,token_type_ids=None):
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask,token_type_ids=token_type_ids)
        pooled_output = outputs.pooler_output  # [CLS]トークンの埋め込み
        pooled_output = self.dropout(pooled_output)
        logits = self.classifier(pooled_output)  # 8感情のスコア（ロジット）
        return logits