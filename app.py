import uuid
import os
from flask import Flask, render_template, session, request, redirect, url_for
import api_client
import game_logic
from werkzeug.security import generate_password_hash, check_password_hash
import storage
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FISH_SECRET_KEY", "default_secret_key")  # Use a default secret key if not set in environment variables
storage.create_tables()

games = {}  
#users = {}   


# A function which counts visits, fetches a puzzle,
# stores its answer on the server under a random game ID, and shows the page
@app.route("/")
def home():
    session["visits"] = session.get("visits", 0) + 1 # Written by AI

    puzzle = api_client.solve_puzzle()
    if puzzle is None:
        return "Could not get a puzzle from the API. Try again later."

    game_id = str(uuid.uuid4()) # Written by AI
    games[game_id] = {"fish": puzzle["fish"], "chest": puzzle["chest"]}
    session["game_id"] = game_id

    message = session.pop("message", "")

    return render_template("index.html",
                           image_url=puzzle["image_url"],
                           score=session.get("score", 0),
                           rounds=session.get("rounds", 0),
                           visits=session["visits"],
                           username=session.get("username"), 
                           is_admin=storage.is_admin(session.get("username")), # Written by AI
                           message=message)



# A function which reads the submitted guess, checks it against the stored answer,
# updates score and rounds in the session, and saves them to the database for logged-in players
@app.route("/guess", methods=["POST"])
def guess():

    try:
        fish = int(request.form["fish"])
        chest = int(request.form["chest"])
    except ValueError:
        return "Please return whole numbers for both fish and chests. <a href='/'>Back to the game</a>"

    answer = games.pop(session.get("game_id"), None)

    if answer is None:
        return "Game session expired or invalid. <a href='/'>Start a new game</a>"

    session["rounds"] = session.get("rounds", 0) + 1

    correct = game_logic.check_answer(answer, fish, chest)
    if correct:
        session["score"] = session.get("score", 0) + 1

    if session.get("username"):
        storage.save_score(session["username"], session.get("score", 0), session["rounds"]) # Written by AI

    if correct:
        return "Correct! <a href='/'>Next puzzzle</a>"
    return f"Wrong. It was {answer['fish']} fish and {answer['chest']} chests. <a href='/'>Next puzzle</a>" 



# A function which shows the sign-up form, hashes the password and saves the new user
@app.route("/register", methods = ["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if username == "" or password == "":
            message = "Please fill in both boxes"
        else:
            saved = storage.add_user(username, generate_password_hash(password))
            if saved:
                return redirect(url_for("login"))
            else:
                message = "The username is already taken."

    return render_template("register.html", message=message)


# A function which checks the password against the stored hash, 
# remembers the user in the session, and loads their saved score
@app.route("/login", methods = ["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        stored_hash = storage.get_password_hash(username)

        if stored_hash is not None and check_password_hash(stored_hash, password):
            session["username"] = username  #stores who logged in
            score, rounds = storage.get_score(username) 
            session["score"] = score
            session["rounds"] = rounds
            return redirect(url_for("home"))  #sends back to the home page
        else:
            message = "Wrong username or password"
    return render_template("login.html", message=message)


# A function which removes the username, score and rounds from the session
@app.route("/logout")
def logout():
    session.pop("username", None) 
    session.pop("score", None)
    session.pop("rounds", None)
    return redirect(url_for("home")) #sends the player back to the game


# A function which fetches the top scores and shows them in a table
@app.route("/leaderboard")
def leaderboard():
    rows = storage.get_top_scores(5)
    return render_template("leaderboard.html", rows=rows)


# A function which refuses anyone who isn’t an admin, 
# and otherwise lists all registered usernames
@app.route("/admin")
def admin():
    username = session.get("username")

    if not username or not storage.is_admin(username):
        return "Not allowed. <a href='/'>Back to the game</a>", 403 # Written by AI

    users = storage.get_all_usernames()
    return render_template("admin.html", username=username, users=users)

if __name__ == "__main__":
    app.run(debug=True)