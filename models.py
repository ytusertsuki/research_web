from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# =====================================
# ユーザー管理
# =====================================
class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(255), unique=True)
    email = db.Column(db.String(255), unique=True)
    password_hash = db.Column(db.String(512))
    is_admin = db.Column(db.Boolean, default=False) 

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    profile = db.relationship("Profile", back_populates="user", uselist=False)
    sessions = db.relationship("Session", back_populates="user", cascade="all, delete-orphan")
    emotion_inputs = db.relationship("EmotionInput", back_populates="user", cascade="all, delete-orphan")


class Profile(db.Model):
    __tablename__ = "profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)

    name = db.Column(db.String(50))
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    region = db.Column(db.String(50))
    height = db.Column(db.Float)
    weight = db.Column(db.Float)
    target_weight = db.Column(db.Float)
    purpose = db.Column(db.Text)

    user = db.relationship("User", back_populates="profile")


# =====================================
# セッション（実験単位）
# =====================================
class Session(db.Model):
    __tablename__ = "sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user_session_number = db.Column(db.Integer, nullable=False)

    condition = db.Column(db.String(1), nullable=False)  # 'A' or 'B'
    session_starttime = db.Column(db.DateTime, default=datetime.utcnow) 
    start_datetime = db.Column(db.DateTime, nullable=True)
    end_datetime = db.Column(db.DateTime, nullable=True)
    completed_flag = db.Column(db.Boolean, default=False)

    # PANAS（前後）
    panas_pre_id = db.Column(db.Integer, db.ForeignKey("panas_scores.id"))
    panas_post_id = db.Column(db.Integer, db.ForeignKey("panas_scores.id"))

    # 関連
    user = db.relationship("User", back_populates="sessions")
    panas_pre = db.relationship("PANASScore", foreign_keys=[panas_pre_id])
    panas_post = db.relationship("PANASScore", foreign_keys=[panas_post_id])
    emotion_inputs = db.relationship("EmotionInput", back_populates="session", cascade="all, delete-orphan")
    baseline_record = db.relationship("BaselineRecord", back_populates="session", uselist=False, cascade="all, delete-orphan")
    feedback_record = db.relationship("FeedbackRecord", back_populates="session", uselist=False, cascade="all, delete-orphan")
    prescription = db.relationship("SelectionLog", back_populates="session", uselist=False)
    exercise_logs = db.relationship("ExerciseLog", back_populates="session", cascade="all, delete-orphan")


# =====================================
# ベースライン質問（睡眠・体調）
# =====================================
class BaselineRecord(db.Model):
    __tablename__ = "baseline_records"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=False)

    sleep_hours = db.Column(db.Float, nullable=True)   # 睡眠時間（例：6.5）
    condition_score = db.Column(db.Integer, nullable=True)  # 体調（例：1〜5）


    session = db.relationship("Session", back_populates="baseline_record")


# =====================================
# フィードバック質問（きつさ・楽しさ・今の感情）
# =====================================
class FeedbackRecord(db.Model):
    __tablename__ = "feedback_records"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=False)

    effort_level = db.Column(db.Integer, nullable=True)    # きつさ（1〜5）
    enjoyment_level = db.Column(db.Integer, nullable=True) # 楽しさ（1〜5）

    # プルチックの8感情
    emotion = db.Column(db.String(20), nullable=False)

    session = db.relationship("Session", back_populates="feedback_record")


# =====================================
# 感情入力（自由記述＋BERT分析）
# =====================================
class EmotionInput(db.Model):
    __tablename__ = "emotion_inputs"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    sending_text = db.Column(db.Text, nullable=False)
    main_emotion = db.Column(db.String(20), nullable=False)

    # プルチック8感情スコア
    joy = db.Column(db.Float, default=0.0)
    trust = db.Column(db.Float, default=0.0)
    fear = db.Column(db.Float, default=0.0)
    surprise = db.Column(db.Float, default=0.0)
    sadness = db.Column(db.Float, default=0.0)
    disgust = db.Column(db.Float, default=0.0)
    anger = db.Column(db.Float, default=0.0)
    anticipation = db.Column(db.Float, default=0.0)

    user = db.relationship("User", back_populates="emotion_inputs")
    session = db.relationship("Session", back_populates="emotion_inputs")


# =====================================
# PANAS スコア
# =====================================
class PANASScore(db.Model):
    __tablename__ = "panas_scores"

    id = db.Column(db.Integer, primary_key=True)
    entry_id = db.Column(db.Integer, nullable=False)
    context = db.Column(db.String(50), nullable=False)  # "pre" or "post"

    # ポジティブ感情項目
    p1 = db.Column(db.Integer)
    p2 = db.Column(db.Integer)
    p3 = db.Column(db.Integer)
    p4 = db.Column(db.Integer)
    p5 = db.Column(db.Integer)
    p6 = db.Column(db.Integer)
    p7 = db.Column(db.Integer)
    p8 = db.Column(db.Integer)

    # ネガティブ感情項目
    n1 = db.Column(db.Integer)
    n2 = db.Column(db.Integer)
    n3 = db.Column(db.Integer)
    n4 = db.Column(db.Integer)
    n5 = db.Column(db.Integer)
    n6 = db.Column(db.Integer)
    n7 = db.Column(db.Integer)
    n8 = db.Column(db.Integer)

    p_total_score = db.Column(db.Integer)
    n_total_score = db.Column(db.Integer)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# =====================================
# 運動処方ログ（選択記録）
# =====================================
class SelectionLog(db.Model):
    __tablename__ = "selection_logs"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"))
    exercise_template_id = db.Column(db.Integer, db.ForeignKey("exercise_templates.id"), nullable=True)

    main_emotion = db.Column(db.String, nullable=False)
    chosen_type = db.Column(db.String, nullable=True)
    equipment_required = db.Column(db.String, nullable=True)
    difficulty_level = db.Column(db.String, nullable=True)
    exercise_category = db.Column(db.String, nullable=False)

    template = db.relationship("ExerciseTemplate", back_populates="selection_logs")
    session = db.relationship("Session", back_populates="prescription")

class ExerciseLog(db.Model):
    __tablename__ = "exercise_logs"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"))

    # 感情・処方タイプ・運動の基本情報
    main_emotion = db.Column(db.String, nullable=False)
    chosen_type = db.Column(db.String, nullable=True)
    exercise_category = db.Column(db.String, nullable=False)

    # 実施環境（屋内・屋外など）
    place = db.Column(db.String, nullable=True)

    session = db.relationship("Session", back_populates="exercise_logs")

# =====================================
# 運動テンプレートと構成要素
# =====================================
class Exercise(db.Model):
    __tablename__ = "exercises"

    id = db.Column(db.Integer, primary_key=True)
    menu_name = db.Column(db.String, nullable=False)
    category = db.Column(db.String, nullable=False)
    target_area = db.Column(db.String, nullable=False)
    equipment = db.Column(db.String, nullable=False)
    video_link = db.Column(db.String, nullable=True)
    description = db.Column(db.Text, nullable=True)
    use_reps = db.Column(db.Boolean, default=False)
    use_seconds = db.Column(db.Boolean, default=False)


class ExerciseTemplate(db.Model):
    __tablename__ = "exercise_templates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String, nullable=False)
    type = db.Column(db.String, nullable=False)
    situation = db.Column(db.Text, nullable=True)
    difficulty = db.Column(db.Text, nullable=True)

    set_items = db.relationship("ExerciseSetItem", back_populates="template", cascade="all, delete-orphan")
    selection_logs = db.relationship("SelectionLog", back_populates="template")


class SetIntensityParameter(db.Model):
    __tablename__ = "set_intensity_parameters"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("exercise_templates.id"))
    strength = db.Column(db.String, nullable=False)
    default_reps = db.Column(db.Integer, nullable=True)
    default_seconds = db.Column(db.Integer, nullable=True)
    default_sets = db.Column(db.Integer, nullable=True)


class ExerciseSetItem(db.Model):
    __tablename__ = "exercise_set_items"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("exercise_templates.id"))
    exercise_id = db.Column(db.Integer, db.ForeignKey("exercises.id"))
    order_in_set = db.Column(db.Integer, nullable=False)

    exercise = db.relationship("Exercise")
    template = db.relationship("ExerciseTemplate", back_populates="set_items")

class ExerciseTable(db.Model):
    __tablename__ = "exercise_tables"

    id = db.Column(db.Integer, primary_key=True)
    menu_name = db.Column(db.String, nullable=False)
    category = db.Column(db.String, nullable=False)
    reps = db.Column(db.Integer, nullable=True)       
    seconds = db.Column(db.Integer, nullable=True) 
    set = db.Column(db.Integer, nullable=False)
    rest = db.Column(db.Integer, nullable=True)
    video_link = db.Column(db.String, nullable=True)
    place = db.Column(db.String, nullable=True)
    use_reps = db.Column(db.Boolean, default=False)
    use_seconds = db.Column(db.Boolean, default=False)

