from flask import Flask,render_template,session,request,url_for,jsonify,redirect
import random
from src.predict import EmotionPredictor
@app.route("/AI", methods=["GET","POST"])
def home():

    example_sentences = [
        "明日の発表が不安",
        "バイトが疲れた",
        "今日はとても楽しかった",
        "なんだか気分が晴れない",
        "やる気が出なくて困っている",
        "久しぶりに友達と話せて嬉しかった",
        "予定通りに進まずイライラした",
        "忙しすぎて休む暇がない",
        "今日は少しだけ前向きな気分",
        "思ったよりうまくできて自信がついた",
        "人と比べて落ち込んだ",
        "小さなことで幸せを感じた",
        "ちゃんと寝られなくてだるい",
        "一人でゆっくりできて安心した",
        "人間関係がうまくいかず悩んでいる",
        "ちょっとしたことで笑えてよかった",
        "自分の成長を感じられて嬉しい",
        "SNSを見てモヤモヤした",
        "もっと頑張らなきゃって焦ってしまう",
        "誰かに認められて救われた気持ちになった"
    ]

    display_sentence = []
    
    if request.method == 'GET':
        for q in range(4):
            random_content = random.choice(example_sentences)
            example_sentences.remove(random_content)
            display_sentence.append(random_content)

        print(display_sentence)
            
        return render_template("wizard/AI.html",page_class="AI-page",display_sentence=display_sentence)
    
    elif request.method == 'POST':
        text = request.form["text_form"]
        print(text)
        predictor = EmotionPredictor("ai_model/bert_emotion_model.pth")
        result = predictor.predict(text)
        for emotion, score in sorted(result, key=lambda x: x[1], reverse=True):
            print(f"{emotion}: {score:.3f}")
        return redirect(url_for('thank_you')) 