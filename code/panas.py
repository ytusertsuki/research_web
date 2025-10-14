
from flask import Flask,render_template,session,request,url_for,jsonify,redirect
import random
from models import db, PANASScore
import datetime

app.secret_key = 'your_secret_key'

app.config['SQLALCHEMY_DATABASE_URI'] = r"sqlite:///C:/Users/yuchi/Desktop/研究室/research_web/database/panas.db"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

@app.route("/", methods=["GET","POST"])
def home():
    questions_list=["活気のある",
                    "誇らしい",
                    "強気な",
                    "きっぱりとした",
                    "気合いの入った",
                    "ワクワクした",
                    "機敏な",
                    "熱狂した",
                    "びくびくした",
                    "おびえた",
                    "うろたえた",
                    "心配した",
                    "ぴりぴりした",
                    "苦悩した",
                    "恥じた",
                    "いらだった"]

    emotion_column_map = {
                '活気のある': 'p1',
                '誇らしい': 'p2',
                '強気な': 'p3',
                'きっぱりとした': 'p4',
                '気合いの入った': 'p5',
                'ワクワクした': 'p6',
                '機敏な': 'p7',
                '熱狂した': 'p8',
                'びくびくした': 'n1',
                'おびえた': 'n2',
                'うろたえた': 'n3',
                '心配した': 'n4',
                'ぴりぴりした': 'n5',
                '苦悩した': 'n6',
                '恥じた': 'n7',
                'いらだった': 'n8'
    }

    values = [1,2,3,4,5,6]
        
    if request.method == 'GET':
        session.pop('shuffled_questions', None)
        if 'shuffled_questions' not in session:
            session['shuffled_questions'] = random.sample(questions_list, len(questions_list))

        return render_template("wizard/panas.html", questions=session["shuffled_questions"], values=values)

   
    elif request.method == 'POST':
        responses = {}
        positive_scores = [0,0,0,0,0,0,0,0]
        negative_scores = [0,0,0,0,0,0,0,0]
        questions = session.get("shuffled_questions", questions_list)
        print(len(questions))
        for i in range(len(questions)):
            responses[f'q{i}'] = request.form.get(f'q{i}')
        print("回答:", responses)

        print("取り出し方2",list(responses.values()))
        for t in list(responses.values()):

            emotion, score = t.split('_')
            score = int(score)
            column = emotion_column_map.get(emotion)
            print(column,score)
            if column.startswith("p"):
                columnIndex = int(column[1])-1
                positive_scores[columnIndex] = score
            elif column.startswith("n"):
                columnIndex = int(column[1])-1
                negative_scores[columnIndex] = score

        sum_positiveScore = sum(positive_scores)
        sum_negativeScore = sum(negative_scores)
        print(sum_positiveScore,sum_negativeScore)


        new_score = PANASScore(
        entry_id=1,
        context="test",
            p1 = positive_scores[0], p2 = positive_scores[1],
            p3 = positive_scores[2], p4 = positive_scores[3],
            p5 = positive_scores[4], p6 = positive_scores[5],
            p7 = positive_scores[6], p8 = positive_scores[7],
            n1 = negative_scores[0], n2 = negative_scores[1],
            n3 = negative_scores[2], n4 = negative_scores[3],
            n5 = negative_scores[4], n6 = negative_scores[5],
            n7 = negative_scores[6], n8 = negative_scores[7],
            p_total_score=sum_positiveScore,
            n_total_score=sum_negativeScore,
            created_at = datetime.datetime.now()
        )

        db.session.add(new_score)
        db.session.commit()
        
        return redirect(url_for('thank_you')) 

    else:
        return abort(400)