from flask import Flask,render_template,session,request,url_for,jsonify,redirect,flash,abort,Response
import random
from models import db, PANASScore,EmotionInput,User,Profile,Session,SelectionLog,SetIntensityParameter,ExerciseTemplate,Exercise,ExerciseSetItem,BaselineRecord,FeedbackRecord,ExerciseLog,ExerciseTable
import datetime
from datetime import date, timedelta,timezone
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
import pandas as pd
from collections import Counter
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from functools import wraps
import os
import requests

app = Flask(__name__)
app.secret_key = 'your_secret_key'

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

HF_SPACE_URL =  "https://yutrobistro-emotion-api.hf.space/predict"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


app.config['SQLALCHEMY_DATABASE_URI'] = os.environ['DATABASE_URL']  # Renderの環境変数を使う
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# with app.app_context():
#     db.create_all()
#     print("✅ SQLite データベースとテーブルを作成しました！")
with app.app_context():
    db.create_all()

EXCEL_FILE = "exercise_master_kai.xlsx"
def delete_session(session_id: int):
    """
    session_id を参照する関連データを先に削除してからセッションを削除
    """
    # baseline_records の削除
    db.session.query(BaselineRecord).filter(BaselineRecord.session_id == session_id).delete()
    
    # emotion_inputs の削除
    db.session.query(EmotionInput).filter(EmotionInput.session_id == session_id).delete()
    
    # sessions の削除
    db.session.query(Session).filter(Session.id == session_id).delete()
    
    db.session.commit()

def init_db():
    with app.app_context():
        print("Excel から初期データを読み込みます…")
        df = pd.read_excel(EXCEL_FILE)

        for _, row in df.iterrows():
            # ID や menu_name で重複チェック
            existing = ExerciseTable.query.filter_by(menu_name=row["menu_name"]).first()
            if existing:
                continue  # 既存ならスキップ

            exercise_table = ExerciseTable(
                menu_name=row["menu_name"],
                category=row["category"],
                reps=int(row["reps"]) if not pd.isna(row["reps"]) else None,
                seconds=int(row["seconds"]) if not pd.isna(row["seconds"]) else None,
                set=int(row["set"]),
                rest=int(row["rest"]) if not pd.isna(row["rest"]) else None,
                video_link=row["video_link"] if not pd.isna(row["video_link"]) else None,
                place=row["place"] if not pd.isna(row["place"]) else None,
                use_reps=("reps" in df.columns and not pd.isna(row["reps"])),
                use_seconds=("seconds" in df.columns and not pd.isna(row["seconds"])),
            )

            db.session.add(exercise_table)

        db.session.commit()
        print("データ投入完了！")

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)  # アクセス拒否
        return f(*args, **kwargs)
    return decorated_function

def ensure_session_exists():
    if "current_session_id" not in session:

        flash("セッション情報が失われました。最初からやり直してください。", "warning")

        return redirect(url_for("type_select"))

    return None

def get_exercise_template_id(category, intensity, situation):
    """
    category: 運動種目
    intensity: 強度
    situation: 場所
    戻り値: ExerciseTemplate.id
    """
    template = ExerciseTemplate.query.filter(
        ExerciseTemplate.type == category,
        ExerciseTemplate.situation.contains(situation),
        ExerciseTemplate.difficulty.contains(intensity)
    ).first()
    return template.id if template else None

def get_exercise_list(category, place):
    exercises = [
        ex for ex in ExerciseTable.query.filter(ExerciseTable.category == category).all()
        if place in ex.place
    ]

    result = []

    for i, ex in enumerate(exercises):
        # レップ数 or 秒数
        reps_or_seconds = None
        if ex.reps is not None and ex.reps != 0:
            reps_or_seconds = ex.reps
            unit = "回"
        elif ex.seconds is not None and ex.seconds != 0:
            reps_or_seconds = ex.seconds
            unit = "秒"
        else:
            reps_or_seconds = None
            unit = ""

        # 次の種目の休憩（最後は None）
        next_rest = exercises[i + 1].rest if i + 1 < len(exercises) else None

        result.append({
            "menu_name":ex.menu_name,
            "reps_or_seconds": reps_or_seconds,
            "unit": unit,
            "sets": ex.set,
            "rest": ex.rest,
            "next_rest": next_rest,
            "video_link": ex.video_link
        })

    return result


@app.route("/")
def index():
    return redirect(url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username =  request.form.get("username")
        email = request.form["email"]
        password = request.form["password"]

        if username:  # 登録処理
            if User.query.filter_by(email=email).first():
                flash("このメールアドレスはすでに登録されています。", "error")
                return redirect(url_for("login"))
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("登録が完了しました。ようこそ！", "success")
            return redirect(url_for("home"))
        else:  # ログイン処理
            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user)
                flash("ログインに成功しました。", "success")
                return redirect(url_for("home"))
            else:
                flash("メールアドレスまたはパスワードが違います。", "error")
                return redirect(url_for("login"))
    return render_template("auth/login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user() 
    session.clear() 
    flash("ログアウトしました。", "info")
    return redirect(url_for("login"))

@app.route("/admin",endpoint="admin")
@login_required
@admin_required
def admin_dashboard():
    users = User.query.all()
    sessions = Session.query.all()
    return render_template("admin/dashboard.html", users=users, sessions=sessions)

@app.route("/admin/delete_magic_session", methods=["POST"])
@login_required
@admin_required
def delete_magic_session():
    session_id = 126  # マジックナンバー

    session_obj = Session.query.get(session_id)
    if not session_obj:
        flash("セッションが存在しません")
        return redirect(url_for("admin"))

    try:
        # PANAS スコアを削除
        if session_obj.panas_pre:
            db.session.delete(session_obj.panas_pre)
        if session_obj.panas_post:
            db.session.delete(session_obj.panas_post)

        # SelectionLog を削除
        if session_obj.prescription:
            db.session.delete(session_obj.prescription)

        # EmotionInput をすべて削除
        for ei in session_obj.emotion_inputs:
            db.session.delete(ei)

        # BaselineRecord を削除
        if session_obj.baseline_record:
            db.session.delete(session_obj.baseline_record)

        # FeedbackRecord を削除
        if session_obj.feedback_record:
            db.session.delete(session_obj.feedback_record)

        # ExerciseLog を削除
        for el in session_obj.exercise_logs:
            db.session.delete(el)

        # 最後に Session 自体を削除
        db.session.delete(session_obj)

        db.session.commit()
        flash(f"セッション {session_id} を削除しました")
    except Exception as e:
        db.session.rollback()
        flash(f"削除中にエラーが発生しました: {e}")

    return redirect(url_for("admin"))

# =====================================
# PANASスコア出力
# =====================================
@app.route("/admin/export/panas", endpoint="export_panas")
@login_required
@admin_required
def admin_export_panas():
    sessions = Session.query.order_by(Session.session_starttime.desc()).all()

    # lazy load される属性を事前にアクセスしておく
    export_data = []
    for s in sessions:
        export_data.append({
            "session_id": s.id,
            "user_id": s.user_id,
            "condition": s.condition,
            "panas_pre": s.panas_pre,
            "panas_post": s.panas_post
        })

    def generate():
        # ヘッダー行
        header = ["session_id", "user_id", "condition"]
        # pre p1~p8, n1~n8
        header += [f"pre_p{i}" for i in range(1,9)]
        header += [f"pre_n{i}" for i in range(1,9)]
        header += ["pre_p_total", "pre_n_total"]
        # post p1~p8, n1~n8
        header += [f"post_p{i}" for i in range(1,9)]
        header += [f"post_n{i}" for i in range(1,9)]
        header += ["post_p_total", "post_n_total"]

        yield ",".join(header) + "\n"

        for data in export_data:
            pre = data["panas_pre"]
            post = data["panas_post"]

            line = [
                str(data["session_id"]),
                str(data["user_id"]),
                data["condition"]
            ]

            # preの個別スコア
            line += [str(getattr(pre, f"p{i}") if pre else "") for i in range(1,9)]
            line += [str(getattr(pre, f"n{i}") if pre else "") for i in range(1,9)]
            line += [str(pre.p_total_score if pre else ""), str(pre.n_total_score if pre else "")]

            # postの個別スコア
            line += [str(getattr(post, f"p{i}") if post else "") for i in range(1,9)]
            line += [str(getattr(post, f"n{i}") if post else "") for i in range(1,9)]
            line += [str(post.p_total_score if post else ""), str(post.n_total_score if post else "")]

            yield ",".join(line) + "\n"

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment;filename=panas.csv"})



# =====================================
# EmotionInput出力
# =====================================
@app.route("/admin/export/emotions", endpoint="export_emotions")
@login_required
@admin_required
def admin_export_emotions():
    sessions = Session.query.options(db.joinedload(Session.emotion_inputs))\
                .order_by(Session.session_starttime.desc()).all()

    def generate():
        yield "user_id,session_id,condition,sending_text,main_emotion,joy,trust,fear,surprise,sadness,disgust,anger,anticipation\n"
        for s in sessions:
            for ei in s.emotion_inputs:
                line = [
                    str(ei.user_id),
                    str(s.id),
                    s.condition,
                    ei.sending_text.replace("\n", " ").replace(",", " "),  
                    ei.main_emotion,
                    f"{ei.joy or 0:.5f}",
                    f"{ei.trust or 0:.5f}",
                    f"{ei.fear or 0:.5f}",
                    f"{ei.surprise or 0:.5f}",
                    f"{ei.sadness or 0:.5f}",
                    f"{ei.disgust or 0:.5f}",
                    f"{ei.anger or 0:.5f}",
                    f"{ei.anticipation or 0:.5f}"
                ]
                yield ",".join(line) + "\n"

    return Response("\ufeff" + "".join(generate()), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment;filename=emotion_inputs.csv"})




# =====================================
# BaselineRecord出力
# =====================================
@app.route("/admin/export/baseline", endpoint="export_baseline")
@login_required
@admin_required
def export_baseline():
    # session も事前に join して読み込む
    records = db.session.query(BaselineRecord).join(Session, BaselineRecord.session_id==Session.id).order_by(Session.session_starttime.desc()).all()


    export_data = []
    for r in records:
        export_data.append({
            "user_id": r.session.user_id,
            "session_id": r.session_id,
            "condition": r.session.condition,
            "sleep_hours": r.sleep_hours,
            "condition_score": r.condition_score
        })

    def generate():
        yield "user_id,session_id,condition,sleep_hours,condition_score\n"
        for r in export_data:
            line = [
                str(r["user_id"]),
                str(r["session_id"]),
                r["condition"],
                str(r["sleep_hours"]) if r["sleep_hours"] is not None else "",
                str(r["condition_score"]) if r["condition_score"] is not None else ""
            ]
            yield ",".join(line) + "\n"

    return Response("\ufeff" + "".join(generate()), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment;filename=baseline_records.csv"})




# =====================================
# FeedbackRecord出力
# =====================================

@app.route("/admin/export/feedback", endpoint="export_feedback")
@login_required
@admin_required
def export_feedback():

    records = db.session.query(FeedbackRecord).join(Session, FeedbackRecord.session_id==Session.id).order_by(Session.session_starttime.desc()).all()

    # 事前に必要な情報を dict に格納
    export_data = []
    for r in records:
        export_data.append({
            "user_id": r.session.user_id,
            "session_id": r.session_id,
            "condition": r.session.condition,
            "effort_level": r.effort_level,
            "enjoyment_level": r.enjoyment_level,
            "emotion": r.emotion
        })

    # CSV 生成
    def generate():
        yield "\ufeffuser_id,session_id,condition,effort_level,enjoyment_level,emotion\n"  # BOM付与
        for r in export_data:
            line = [
                str(r["user_id"]),
                str(r["session_id"]),
                r["condition"],
                str(r["effort_level"]) if r["effort_level"] is not None else "",
                str(r["enjoyment_level"]) if r["enjoyment_level"] is not None else "",
                r["emotion"]
            ]
            yield ",".join(line) + "\n"

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment;filename=feedback_records.csv"})

# =====================================
# Session + PANAS + Feedback + Emotion + Baseline 一括出力
# =====================================
from flask import Response
from sqlalchemy.orm import joinedload

@app.route("/admin/export/all_sessions", endpoint="export_all_sessions")
@login_required
@admin_required
def export_all_sessions():
    # Session を起点に、必要なリレーションをまとめて取得
    sessions = Session.query.options(
        joinedload(Session.panas_pre),
        joinedload(Session.panas_post),
        joinedload(Session.feedback_record),
        joinedload(Session.exercise_logs)
    ).order_by(Session.session_starttime.desc()).all()

    def generate():
        # BOM付きヘッダー
        yield "\ufeffuser_id,session_id,condition,session_starttime,start_datetime,end_datetime,pre_p1,pre_p2,pre_p3,pre_p4,pre_p5,pre_p6,pre_p7,pre_p8,pre_n1,pre_n2,pre_n3,pre_n4,pre_n5,pre_n6,pre_n7,pre_n8,pre_p_total,pre_n_total,post_p1,post_p2,post_p3,post_p4,post_p5,post_p6,post_p7,post_p8,post_n1,post_n2,post_n3,post_n4,post_n5,post_n6,post_n7,post_n8,post_p_total,post_n_total,feedback_effort,feedback_enjoyment,feedback_emotion,exercise_logs\n"

        for s in sessions:
            line = [
                str(s.user_id),
                str(s.id),
                s.condition or "",
                str(s.session_starttime) if s.session_starttime else "",
                str(s.start_datetime) if s.start_datetime else "",
                str(s.end_datetime) if s.end_datetime else ""
            ]

            # PANAS pre
            pre = s.panas_pre
            line += [str(getattr(pre, f"p{i}") if pre else "") for i in range(1,9)]
            line += [str(getattr(pre, f"n{i}") if pre else "") for i in range(1,9)]
            line += [str(pre.p_total_score if pre else ""), str(pre.n_total_score if pre else "")]

            # PANAS post
            post = s.panas_post
            line += [str(getattr(post, f"p{i}") if post else "") for i in range(1,9)]
            line += [str(getattr(post, f"n{i}") if post else "") for i in range(1,9)]
            line += [str(post.p_total_score if post else ""), str(post.n_total_score if post else "")]

            # Feedback（1件のみ）
            fb = s.feedback_record
            line += [
                str(fb.effort_level if fb and fb.effort_level is not None else ""),
                str(fb.enjoyment_level if fb and fb.enjoyment_level is not None else ""),
                fb.emotion if fb and fb.emotion else ""
            ]

            # ExerciseLogs（複数あれば | で結合）
            exercises = []
            for ex in s.exercise_logs:
                ex_str = f"{ex.exercise_category} ({ex.chosen_type or ''}, {ex.place or ''})"
                exercises.append(ex_str)
            line += ["|".join(exercises)]

            # 日本語も含むので str() で None を空文字にし、join で文字化け防止
            line = [str(x) for x in line]
            yield ",".join(line) + "\n"

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=all_sessions.csv"})


@app.route("/home", methods=["GET"])
@login_required
def home():
    if request.method == 'GET':
        # user = User.query.filter_by(email="y220342@mail.ryukoku.ac.jp").first()

        # # 管理者権限を付与
        # user.is_admin = True

        # # 変更を保存
        # db.session.commit()
        JST = timezone(timedelta(hours=9))
        profile_display = current_user.profile
        today = datetime.datetime.now(JST).date() 
        start_of_week = datetime.datetime.combine(today - timedelta(days=today.weekday()), datetime.datetime.min.time(), JST)
        end_of_week   = datetime.datetime.combine(today - timedelta(days=today.weekday()) + timedelta(days=6), datetime.datetime.max.time(), JST)

        # --- 今週のセッションを取得 ---
        week_sessions = (
            db.session.query(Session)
            .filter(
                Session.user_id == current_user.id,
                Session.completed_flag == True,
                Session.session_starttime >= start_of_week,
                Session.session_starttime <= end_of_week,
            )
            .all()
        )

        # 実施された日付（date型の集合）
        completed_days = {s.session_starttime.astimezone(JST).date() for s in week_sessions}

        # 曜日データ作成
        weekdays = ["月", "火", "水", "木", "金", "土", "日"]
        week_data = []
        for i in range(7):
            d = (start_of_week + timedelta(days=i)).date()
            week_data.append({
                "label": weekdays[i],
                "date": d,
                "done": d in completed_days,
                "is_today": d == today
            })

        recent_session = (
            Session.query
            .filter_by(user_id=current_user.id)
            .order_by(Session.id.desc())
            .first()
        )
        emotion_icons = {
            "喜び": "😊", "悲しみ": "😢", "怒り": "😡", "信頼": "😌","恐れ":"😖","驚き":"😮","嫌悪":"😵","期待":"😉"
        }



        session_pairs = []
        if recent_session:
            # pre: EmotionInput（セッション内は1件だけ想定）
            ei = recent_session.emotion_inputs[0] if recent_session.emotion_inputs else None
            pre_name = ei.main_emotion if ei else None
            pre_icon = emotion_icons.get(pre_name, "—") if pre_name else "—"

            # post: FeedbackRecord（uselist=False）
            fb = recent_session.feedback_record
            post_name = fb.emotion if fb else None
            post_icon = emotion_icons.get(post_name, "—") if post_name else "—"

            session_pairs.append({
                "session_id": recent_session.user_session_number,  
                "session_label": f"Session {recent_session.user_session_number}",
                "pre": {"name": pre_name, "icon": pre_icon},
                "post": {"name": post_name, "icon": post_icon},
                "session_time": getattr(recent_session, "session_starttime", None)
            })
        return render_template("dashboard/home.html",page_class="home",profile_display=profile_display, week_data=week_data,session_pairs=session_pairs)


# =====================================
# A/B分岐
# =====================================
@app.route("/type_select", methods=["GET","POST"])
@login_required
def type_select():
    if request.method == 'GET':
        return render_template("wizard/type_select.html")
    elif request.method == "POST":
        type_tag = request.form["action"]
        session["condition"] = type_tag
        print(type_tag)
        old_sessions = Session.query.filter(
            Session.user_id == current_user.id,
            Session.completed_flag == False
        ).all()
        for s in old_sessions:
            db.session.delete(s)
        db.session.commit()

        last_number = (
            db.session.query(db.func.max(Session.user_session_number))
            .filter_by(user_id=current_user.id)
            .scalar()
        )

        JST = timezone(timedelta(hours=9))
        new_session = Session(
            user_id=current_user.id,
            user_session_number=(last_number or 0) + 1,
            condition = type_tag,
            session_starttime=datetime.datetime.now(JST)
        )

        db.session.add(new_session)
        db.session.commit()

        print(f"新しいセッションを作成しました: ID = {new_session.id}")
        session['current_session_id'] = new_session.id
        return redirect(url_for("baseline"))
    
        

@app.route("/input_text", methods=["GET","POST"])
@login_required
def input_text():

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

        session["text"] = text
        payload = {"text": text}

        try:
            response = requests.post(HF_SPACE_URL, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            analysis_results = data.get("result", [])
            session["analysis_results"] = analysis_results
        except Exception as e:
            print(f"⚠️ 推論リクエストエラー: {e}")
            analysis_results = []

        # 結果が空の場合の安全処理
        if not analysis_results:
            return render_template("dashboard/home.html", message="感情分析に失敗しました。Spaceが起動中か確認してください。")
        
        return redirect(url_for('select')) 
@app.route("/panas", methods=["GET","POST"])
@login_required
def panas():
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

    result = ensure_session_exists()
    if result:
        return result   
    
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
        session_id = session['current_session_id']
        JST = timezone(timedelta(hours=9))

        panas_pre = PANASScore(
        entry_id=current_user.id,
        context="pre",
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
            created_at = datetime.datetime.now(JST)
        )

        db.session.add(panas_pre)
        db.session.commit()  # ここでIDが確定

        # 2. 該当セッションに紐づけ
        current_session = Session.query.get(session_id)  # 事前に作った session の ID を使う
        current_session.panas_pre = panas_pre

        db.session.commit()

        type_tag = session["condition"]
        return redirect(url_for("input_text"))

    else:
        return abort(400)

@app.route("/after_panas", methods=["GET","POST"])
@login_required
def after_panas():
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
    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == 'GET':
        session.pop('shuffled_questions', None)
        JST = timezone(timedelta(hours=9))
        if 'shuffled_questions' not in session:
            session['shuffled_questions'] = random.sample(questions_list, len(questions_list))
        
            session_id = session.get("current_session_id")
            if not session_id:
                return "セッションが見つかりません", 400

            current_session = Session.query.get(session_id)
            if not current_session:
                return "無効なセッションIDです", 404

            current_session.end_datetime = datetime.datetime.now(JST)
            db.session.commit()

            print(f"終了時間を記録しました: {current_session.end_datetime}")
        
        return render_template("wizard/panas_after.html", questions=session["shuffled_questions"], values=values)

   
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
        JST = timezone(timedelta(hours=9))

        session_id = session['current_session_id']
        panas_post = PANASScore(
        entry_id=current_user.id,
        context="post",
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
            created_at =  datetime.datetime.now(JST)
        )

        current_session = Session.query.get(session_id)
        current_session.panas_post = panas_post

        db.session.commit()
        # DBに保存
        db.session.add(panas_post)
        db.session.add(current_session)  # 念のため session も add
        db.session.commit()

        return redirect(url_for("feedback"))

@app.route("/select", methods=["GET","POST"])
@login_required
def select():
    emotion_exchange = {
                        "joy" : "喜び",
                        "trust" : "信頼",
                        "fear" : "恐れ",
                        "surprise" : "驚き",
                        "sadness" : "悲しみ",
                        "disgust": "嫌悪",
                        "anger" : "怒り",
                        "anticipation" : "期待"
    }

    prescription_type = {
        "joy": [
                {
                    "label": "バランスを取り戻す",
                    "type": "調整",
                    "icon": "fa-solid fa-moon",
                    "explanation":"静かに動きながら、心と体のバランスを整える"
                },
                {
                    "label": "新しい挑戦",
                    "type": "チャレンジ",
                    "icon": "fa-solid fa-trophy",
                    "explanation":"少し負荷のある運動で、達成感と喜びを味わう"
                }
        ],
        "trust": [
                {
                    "label": "つながりを感じる",
                    "type": "内省",
                    "icon": "fa-solid fa-hands-holding-circle",
                    "explanation":"心の安定に意識を向け、自分を受け入れる"
                },
                {
                    "label": "穏やかさを深める",
                    "type": "癒やし",
                    "icon": "fa-solid fa-leaf",
                    "explanation":"静かな動きで心を落ち着け、リラックスする"
                }
        ],
        "fear": [
                {
                    "label": "視点を変えてみる",
                    "type": "再構築",
                    "icon": "fa-solid fa-lightbulb",
                    "explanation": "今の状況の別の見方を考え、前向きな意味を見つける"
                },
                {
                    "label": "心を落ち着ける",
                    "type": "沈静",
                    "icon": "fa-solid fa-hands-holding-circle",
                    "explanation": "ゆっくり呼吸しながら、気持ちを穏やかに整える"
                }
        ],
        "surprise": [
                {
                    "label": "バランスを取り戻す",
                    "type": "調整",
                    "icon": "fa-solid fa-moon",
                    "explanation":"静かに動きながら、心と体のバランスを整える"
                },
                {
                    "label": "驚きを外に流す",
                    "type": "発散",
                    "icon": "fa-solid fa-bolt-lightning",
                    "explanation":"体を動かして、気持ちを解放する"
                }
        ],
        "sadness":[
                {
                    "label": "心を優しくほぐす",
                    "type": "癒やし",
                    "icon": "fa-solid fa-leaf",
                    "explanation":"呼吸や静かな動きで心を優しくほぐす"
                },
                {
                    "label": "気持ちを受けとめる",
                    "type": "内省",
                    "icon": "fa-solid fa-hands-holding-circle",
                    "explanation":"心にある悲しみを静かに感じ取り、落ち着きを取り戻す"
                }
        ],
        "disgust": [
                {
                    "label": "気持ちを受けとめる",
                    "type": "内省",
                    "icon": "fa-solid fa-hands-holding-circle",
                    "explanation":"心にある悲しみを静かに感じ取り、落ち着きを取り戻す"
                },
                {
                    "label": "視点を変えてみる",
                    "type": "再構築",
                    "icon": "fa-solid fa-lightbulb",
                    "explanation": "今の状況の別の見方を考え、前向きな意味を見つける"
                }
        ],
        "anger": [
                {
                    "label": "力を解き放つ",
                    "type": "発散",
                    "icon": "fa-solid fa-bolt-lightning",
                    "explanation":"強めの運動で、怒りを安全に解放する"
                },
                {
                    "label": "視点を変えてみる",
                    "type": "再構築",
                    "icon": "fa-solid fa-lightbulb",
                    "explanation": "今の状況の別の見方を考え、前向きな意味を見つける"
                },
                {
                    "label": "心を落ち着ける",
                    "type": "沈静",
                    "icon": "fa-solid fa-hands-holding-circle",
                    "explanation": "ゆっくり呼吸しながら、気持ちを穏やかに整える"
                }
        ],
        "anticipation": [
                {
                    "label": "バランスを取り戻す",
                    "type": "調整",
                    "icon": "fa-solid fa-moon",
                    "explanation":"静かに動きながら、心と体のバランスを整える"
                },
                {
                    "label": "新しい挑戦",
                    "type": "チャレンジ",
                    "icon": "fa-solid fa-trophy",
                    "explanation":"少し負荷のある運動で、達成感と喜びを味わう"
                }
        ],
                                             
    }
    result = ensure_session_exists()
    if result:
        return result   
    if request.method == 'GET':
        analysis_results = session.get("analysis_results",[])
        #データベース向け（セッション管理）
        for emo, point in analysis_results:
            session[emo] = point
        #英文感情出力
        max_emotion = analysis_results[0][0]
        select = prescription_type[max_emotion]
        print("感情スコアリスト:", analysis_results)
        scores_dict = dict(analysis_results)
        
        
        session["max_emotion"] = max_emotion
        #日本語、スコア
        analysis_results_jp = [(emotion_exchange.get(emotion, emotion), score) for emotion, score in analysis_results]
        main_emotion = emotion_exchange[analysis_results[0][0]]
        sent_text = session.get("text")
        type_tag = session["condition"]
        session_id = session['current_session_id']
        session["main_emotion"] = main_emotion
        new_input = EmotionInput(
                session_id=session_id,
                user_id=current_user.id,
                sending_text = sent_text,
                main_emotion=main_emotion,
                joy=scores_dict["joy"],
                trust=scores_dict["trust"],
                fear=scores_dict["fear"],
                surprise=scores_dict["surprise"],
                sadness=scores_dict["sadness"],
                disgust=scores_dict["disgust"],
                anger=scores_dict["anger"],
                anticipation=scores_dict["anticipation"]
        )

        db.session.add(new_input)
        db.session.commit()
        
        
        return render_template("wizard/select.html",page_class="select",analysis_results=analysis_results,jp_emotion = analysis_results_jp,sent_text=sent_text,selects=select,type_tag=type_tag)
    
    elif request.method == "POST":
        prescriptionType = request.form["prescription"]
        print(prescriptionType)
        session["prescription"] = prescriptionType
        return redirect(url_for('element'))

@app.route("/element", methods=["GET","POST"])
@login_required
def element():
    exercise_tools = {
        "joy": {
            "調整": {
                "ウォーキング": ["ジム", "屋外"]
            },
            "チャレンジ": {
                "筋トレ": ["家", "ジム"]
            }
        },
        "trust": {
            "内省": {"静的ストレッチ": ["家"]},
            "癒やし": {"ヨガ": ["家"]},
        },
        "fear": {
            "沈静": {"呼吸法": ["家"]},
            "再構築": {"ピラティス": ["家"]}
        },
        "surprise": {
            "発散": {"動的ストレッチ": ["家", "ジム"]},
            "調整": {"ウォーキング": ["ジム", "屋外"]}
        },
        "sadness": {
            "内省": {"静的ストレッチ": ["家"]},
            "癒やし": {"ヨガ": ["家"]}
        },
        "disgust": {
            "内省": {"静的ストレッチ": ["家"]},
            "再構築": {"ピラティス": ["家"]}
        },
        "anger": {
            "発散": {"動的ストレッチ": ["家"]},
            "調整": {"ヨガ": ["家"]},
            "再構築": {"ピラティス": ["家"]}
        },
        "anticipation": {
            "調整": {"ヨガ": ["家"]},
            "チャレンジ": {"筋トレ": ["家", "ジム"]}
        }
    }

    places = {
        "ジム": {
            "img": "/static/img/selector_img/inthegym.jpg",
            "value":"屋内（ジム）",
            "説明": "ジムにて"
        },
        "家": {
            "img": "/static/img/selector_img/house.jpg",
            "value": "屋内（家）",
            "説明": "家で"
        },
        "屋外": {
            "img": "/static/img/selector_img/outdoor.jpg",
            "value": "屋外",
            "説明": "屋外で"
        },
        "座りながら": {
            "img": "/static/img/selector_img/sitdown.jpg",
            "value": "座りながら",
            "説明": "座りながら"
        },
        "寝ながら": {
            "img": "/static/img/selector_img/sleepstate.jpg",
            "value": "寝ながら",
            "説明": "寝ながら"
        },
        "移動中": {
            "img": "/static/img/selector_img/move.jpg",
            "value": "移動中",
            "説明": "移動中に"
        }
    }

    effects = {
        "発散": "たまった感情を体を動かして外に出しましょう",
        "沈静": "心の動きを静めて落ち着きを取り戻しましょう",
        "癒やし": "自分をいたわり、心を穏やかに整えましょう",
        "調整": "心と体のバランスを整えましょう",
        "チャレンジ": "新しいことに挑戦して自信を高めましょう",
        "内省": "気持ちをじっくり見つめ直しましょう",
        "再構築": "気持ちを整理し、新しい視点を持ちましょう"
    }

    result = ensure_session_exists()
    if result:
        return result   

    if request.method == "GET":
        print("送られた文:", session["text"])
        print("主要感情:", session["max_emotion"])
        print("喜び",session["joy"] )
        print("信頼",session["trust"]) 
        print("恐れ",session["fear"]) 
        print("驚き",session["surprise"]) 
        print("悲しみ",session["sadness"])
        print("嫌悪",session["disgust"]) 
        print("怒り",session["anger"]) 
        print("期待",session["anticipation"])
        emotion = session["max_emotion"]
        prescription = session["prescription"]

        exercises = exercise_tools.get(emotion, {}).get(prescription, {})

        effect_explanation = effects[prescription]


        for exercise, tools in exercises.items():
            exercise_name = exercise       # 種目名
            session["exercise"] = exercise_name
            place_list = tools             # 場所リスト

        print("種目:", exercise_name)
        print("場所リスト:", place_list)

        return render_template("wizard/element.html",page_class="element",exercise=exercise_name,place_list=place_list,places=places , explanation=effect_explanation)
    
    elif request.method == "POST":
        situation = request.form.get("situation")
        session["situation"] = situation
        difficulty = request.form.get("diffculty-radio")
        print(situation,difficulty)
        session["difficulty"] = difficulty
        emotion = session["max_emotion"]
        prescription = session["prescription"]
        exercise = session["exercise"]
        print(emotion,exercise)
        print(prescription)
        session_id = session['current_session_id']

        new_log = ExerciseLog(
            session_id=session_id,
            main_emotion=emotion,
            chosen_type=prescription,
            exercise_category=exercise,
            place=situation
        )

        # DBに保存
        db.session.add(new_log)
        db.session.commit()
        result = get_exercise_list(exercise, situation)

        if not result:
            print("該当する運動がありません")
        else:
            for ex in result:
                print(f"{ex['menu_name']}\t{ex['reps_or_seconds']}\t{ex['sets']}セット")


        return redirect(url_for('menu_display'))

@app.route("/menu_display", methods=["GET","POST"])
@login_required
def menu_display():
    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == "GET":
        exercise = session["exercise"]
        situation = session["situation"]
        difficulty = session["difficulty"]
        result = get_exercise_list(exercise, situation)
        return render_template("wizard/menu_display.html",page_class="menu_display",result=result,situation=situation,exercise=exercise)
    
@app.route("/execute", methods=["GET","POST"])
@login_required
def execute():
    if request.method == "GET":
        exercise = session["exercise"]
        situation = session["situation"]
        difficulty = session["difficulty"]
        result = get_exercise_list(exercise, situation)
        total_sets = sum(ex['sets'] for ex in result) 
        session_id = session.get("current_session_id")  # ← ここで取得！
        JST = timezone(timedelta(hours=9))
        if not session_id:
            return "セッションが見つかりません", 400

        current_session = Session.query.get(session_id)
        if not current_session:
            return "無効なセッションIDです", 404

        current_session.start_datetime = datetime.datetime.now(JST)
        db.session.commit()

        print(f"開始時間を記録しました: {current_session.start_datetime}")
        return render_template("wizard/execute.html",page_class="execute",exercises=result, total_sets=total_sets)
    
@app.route("/exercise_self", methods=["GET","POST"])
@login_required
def exercise_self():
    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == "GET":
        session_id = session.get("current_session_id")  # ← ここで取得！
        JST = timezone(timedelta(hours=9))
        if not session_id:
            return "セッションが見つかりません", 400

        current_session = Session.query.get(session_id)
        if not current_session:
            return "無効なセッションIDです", 404

        current_session.start_datetime = datetime.datetime.now(JST)
        db.session.commit()

        print(f"開始時間を記録しました: {current_session.start_datetime}")    
        return render_template("wizard/exercise_self.html")
    

@app.route("/exercise_select", methods=["GET","POST"])
@login_required
def exercise_select():
    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == "GET":
        exercises_category = {
            "有酸素運動": {
                "img": "/static/img/exercise_category/Aerobic.jpg",
                "value":"有酸素運動",
                "説明":" 有酸素運動"
            },
            "筋トレ": {
                "img": "/static/img/exercise_category/weighttraining.jpg",
                "value": "筋トレ",
                "説明": "筋トレ"
            },
            "ヨガ": {
                "img": "/static/img/exercise_category/yoga.jpg",
                "value": "ヨガ",
                "説明": "ヨガ"
            },
            "ピラティス": {
                "img": "/static/img/exercise_category/Pilates.jpg",
                "value": "ピラティス",
                "説明": "ピラティス"
            },
            "静的ストレッチ": {
                "img": "/static/img/exercise_category/staticstretch.jpg",
                "value": "静的ストレッチ",
                "説明": "静的ストレッチ"
            },
            "呼吸法": {
                "img": "/static/img/exercise_category/Dynamicstretch.jpg",
                "value": "呼吸法",
                "説明": "呼吸法"
            },
            "動的ストレッチ": {
                "img": "/static/img/exercise_category/HIIT.jpg",
                "value": "動的ストレッチ",
                "説明": "動的ストレッチ"
            }
        }
        return render_template("wizard/exercise_select.html",page_class = "exercise_select",exercise_category=exercises_category)
    
    elif request.method == "POST":
        place = request.form.get("location") 
        ex_category = request.form.get("category")
        print(ex_category)
        emotion = session["max_emotion"]
        session_id = session['current_session_id']
        new_log = ExerciseLog(
            session_id=session_id,
            main_emotion=emotion,
            exercise_category=ex_category,
            place=place
        )

        # DBに保存
        db.session.add(new_log)
        db.session.commit()
    
        return redirect(url_for("after_panas"))


@app.route("/baseline", methods=["GET","POST"])
@login_required
def baseline():

    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == "GET":
        return render_template("wizard/baseline.html",page_class="feedback")
    
    elif request.method == "POST":
        condition = int(request.form.get("condition"))
        Sleeptime = float(request.form.get("Sleeptime"))

        print(condition)
        print(Sleeptime)
        session_id = session['current_session_id']
        baseline = BaselineRecord(
            session_id=session_id,
            sleep_hours=Sleeptime,
            condition_score=condition
        )
        db.session.add(baseline)
        db.session.commit()
        return redirect(url_for("panas"))       
    
    
@app.route("/feedback", methods=["GET","POST"])
@login_required
def feedback():
    result = ensure_session_exists()
    if result:
        return result   
    
    if request.method == "GET":
        type_tag = session["condition"]
        return render_template("wizard/feedback.html",page_class="feedback",type_tag=type_tag)
    
    elif request.method == "POST":
        difficulty = request.form.get("rpe")
        enjoyment = request.form.get("enjoyment")
        emotion = request.form.get("emotion")
        session_id = session['current_session_id']
        new_feedback = FeedbackRecord(
            session_id=session_id,
            effort_level=difficulty,
            enjoyment_level=enjoyment,
            emotion = emotion
        )

        db.session.add(new_feedback)
        session_id = session.get("current_session_id")
        if not session_id:
            return "セッションが見つかりません", 400

        current_session = Session.query.get(session_id)
        if not current_session:
            return "無効なセッションIDです", 404

        current_session.completed_flag = True
        db.session.commit()

        print(f"セッション完了: ID = {session_id}")
        session.pop("current_session_id", None)

        print(difficulty,enjoyment,emotion)
        return redirect(url_for("home"))

@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():
    if request.method == 'GET':
        return render_template("dashboard/profile.html",page_class="profile",profile_display=current_user.profile)
    
    elif request.method == "POST":
        action = request.form.get("action")
        print(action)
        if action == "save_basic":
            name = request.form.get("name")
            age = request.form.get("age")
            gender = request.form.get("sex")
            region = request.form.get("from")
            print(age,gender,region)

            if not current_user.profile:
                # 新規作成
                profile = Profile(user_id=current_user.id, name=name, age=age,gender=gender,region=region)
                db.session.add(profile)
            else:
                # 既存のプロフィールに追加・更新
                current_user.profile.name = name
                current_user.profile.age = age
                current_user.profile.gender = gender
                current_user.profile.region = region

        elif action == "save_body":
            height = request.form.get("height")
            weight = request.form.get("weight")
            goal_weight = request.form.get("goal_weight")
            exercise_goal = request.form.get("exercise_goal")

            print(height,weight,goal_weight,exercise_goal)

            if not current_user.profile:
                # Profile がまだなければ作成
                profile = Profile(
                    user_id=current_user.id,
                    height=height,
                    weight=weight,
                    target_weightt=goal_weight,
                    purpose=exercise_goal
                )
                db.session.add(profile)
            else:
                # 既存Profileに上書き
                profile = current_user.profile
                profile.height = height
                profile.weight = weight
                profile.target_weight = goal_weight
                profile.purpose = exercise_goal
            
        profile_display = current_user.profile

        db.session.commit()
        return render_template("dashboard/profile.html",page_class="profile", profile_display= profile_display)

@app.route("/record", methods=["GET"])
def record():
    emotion_scores = []
    if request.method == 'GET':
        last_session = Session.query.filter_by(user_id=current_user.id) \
                            .order_by(Session.id.desc()).first()
        
        if last_session and last_session.emotion_inputs:
            ei_last = last_session.emotion_inputs[0]  # セッション内は1件だけ
            emotion_scores = [
                ei_last.joy, ei_last.trust, ei_last.fear, ei_last.anticipation,
                ei_last.surprise, ei_last.sadness, ei_last.disgust, ei_last.anger
            ]
            pre_emotion = ei_last.main_emotion 
            print("pre_emotion",pre_emotion)
            max_score = max(emotion_scores)
        else:
            emotion_scores = [0] * 8
            max_score = 0
            print(emotion_scores)

        logs = ExerciseLog.query.join(Session).filter(Session.user_id == current_user.id).all()

        

        # カテゴリを集計
        categories = [log.exercise_category for log in logs if log.exercise_category]
        counts = Counter(categories)

        labels = list(counts.keys())
        category_data = list(counts.values())
        #セッション完了カウント
        completed_count = db.session.query(func.count(Session.id)) \
        .filter_by(user_id=current_user.id, completed_flag=True) \
        .scalar()

        line_sessions = Session.query.filter_by(user_id=current_user.id).order_by(Session.id.asc()).all()
    
        joy_list = []
        sadness_list = []
        session_labels = []  # セッションIDや日付をラベルに

        for line_session in line_sessions:
            if line_session.emotion_inputs:
                ei_line = line_session.emotion_inputs[0]  # 各セッション1件だけ
                joy_list.append(ei_line.joy)
                sadness_list.append(ei_line.sadness)
                session_labels.append(f"Session {line_session.user_session_number}") 
        recent_sessions = (
            Session.query
            .filter_by(user_id=current_user.id)
            .order_by(Session.id.desc())
            .limit(3)
            .all()
        )

        # 感情 → アイコン対応表（自由に変更OK）
        emotion_icons = {
            "喜び": "😊", "悲しみ": "😢", "怒り": "😡", "信頼": "😌","恐れ":"😖","驚き":"😮","嫌悪":"😵","期待":"😉"
        }

        session_pairs = []
        for recent_session in recent_sessions:
            # pre: EmotionInput（セッション内は1件だけ想定）
            ei = recent_session.emotion_inputs[0] if recent_session.emotion_inputs else None
            pre_name = ei.main_emotion if ei else None
            pre_icon = emotion_icons.get(pre_name, "—") if pre_name else "—"

            # post: FeedbackRecord via relationship feedback_record (uselist=False)
            fb = recent_session.feedback_record
            post_name = fb.emotion if fb else None
            post_icon = emotion_icons.get(post_name, "—") if post_name else "—"

            session_pairs.append({
                "session_id": recent_session.user_session_number,  
                "session_label": f"Session {recent_session.user_session_number}",
                "pre": {"name": pre_name, "icon": pre_icon},
                "post": {"name": post_name, "icon": post_icon},
                "session_time": getattr(recent_session, "session_starttime", None)
            })

        date_sessions = (
            db.session.query(Session)
            .filter_by(user_id=current_user.id, completed_flag=True)
            .order_by(Session.session_starttime.desc())
            .all()
        )

        # 日付のみ抽出
        dates = [date_session.session_starttime.date() for date_session in date_sessions]

        # --- streak計算（昨日までを基準） ---
        streak = 0

        if dates:
            yesterday = date.today() - timedelta(days=1)
            current_day = yesterday

            for d in dates:
                if d == current_day:
                    streak += 1
                    current_day -= timedelta(days=1)
                elif d == current_day - timedelta(days=1):
                    # 1日空いていたら終了
                    break
                else:
                    break


        return render_template("dashboard/record.html",page_class="record",emotion_scores = emotion_scores, max_score = max_score,labels = labels,category_data=category_data,completed_count=completed_count,joy_list=joy_list,sadness_list=sadness_list,session_labels=session_labels,session_pairs=session_pairs,streak=streak)
    

@app.route("/search", methods=["GET"])
@login_required
def search():
    if request.method == 'GET':
        return render_template("dashboard/find_exercise.html",page_class="find_exercise")
    
@app.route("/thank_you")
def thank_you():
    return "ご回答ありがとうございました！"
if __name__ == "__main__":
    app.run(debug=True)
