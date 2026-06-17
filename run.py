from app import app, init_db

init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5000, use_reloader=False)