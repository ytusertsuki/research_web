from app import app, init_db

if __name__ == "__main__":
    with app.app_context():
        init_db()
        print("初期データ投入完了！")