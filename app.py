from flask import Flask, request, jsonify, render_template_string, session
import os
import random
import secrets
import threading
import time

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

# Each browser gets a separate player ID. Each game gets its own game ID.
# This in-memory store is suitable for local testing; it resets when the server stops.
games = {}
games_lock = threading.RLock()

PRIZES = [
    "₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh",
    "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE"
]

STARTING_LIFELINES = {"5050": 1, "audience": 1, "phone": 1, "flip": 1}

# 20 general-knowledge questions. Ten fresh arithmetic questions are added
# each time a game starts, so each game samples from a pool of 30 questions.
REAL_QUESTIONS = [
    {"q": "Bharat ki rajdhani kya hai?", "correct": "New Delhi", "wrong": ["Mumbai", "Kolkata", "Chennai"]},
    {"q": "Sabse bada mahasagar kaunsa hai?", "correct": "Pacific Ocean", "wrong": ["Atlantic Ocean", "Indian Ocean", "Arctic Ocean"]},
    {"q": "Pani kae rasayanik sutra kya hai?", "correct": "H2O", "wrong": ["CO2", "O2", "NaCl"]},
    {"q": "HTML ka full form kya hai?", "correct": "Hyper Text Markup Language", "wrong": ["High Text Language", "Hyper Tabular", "Home Tool"]},
    {"q": "Bharat ko azaadi kab mili?", "correct": "1947", "wrong": ["1945", "1950", "1942"]},
    {"q": "Duniya ka sabse uncha parvat kaunsa hai?", "correct": "Mount Everest", "wrong": ["K2", "Kanchenjunga", "Makalu"]},
    {"q": "Sabse tez daudne wala zameeni jaanwar kaunsa hai?", "correct": "Cheetah", "wrong": ["Sher", "Ghoda", "Kutta"]},
    {"q": "Ek vayask insaan ke sharir mein aam taur par kitni haddiyan hoti hain?", "correct": "206", "wrong": ["200", "210", "250"]},
    {"q": "Surya se sabse nazdeek grah kaunsa hai?", "correct": "Mercury", "wrong": ["Earth", "Venus", "Mars"]},
    {"q": "Taj Mahal kis sheher mein hai?", "correct": "Agra", "wrong": ["Delhi", "Jaipur", "Lucknow"]},
    {"q": "1 KiB (kibibyte) mein kitne bytes hote hain?", "correct": "1024", "wrong": ["1000", "512", "2048"]},
    {"q": "Bijli aur lightning par prayogon ke liye kaun prasiddh the?", "correct": "Benjamin Franklin", "wrong": ["Newton", "Nikola Tesla", "Einstein"]},
    {"q": "Duniya ka sabse bada planet kaunsa hai?", "correct": "Jupiter", "wrong": ["Earth", "Saturn", "Neptune"]},
    {"q": "Sookhi hawa mein oxygen lagbhag kitne pratishat hoti hai?", "correct": "21%", "wrong": ["50%", "10%", "78%"]},
    {"q": "Vacuum mein roshni ki speed lagbhag kitni hoti hai?", "correct": "3 Lakh km/s", "wrong": ["1 Lakh km/s", "5 Lakh km/s", "10 Lakh km/s"]},
    {"q": "Bharat ka rashtriya pakshi kaunsa hai?", "correct": "Mor", "wrong": ["Kauwa", "Tota", "Kabootar"]},
    {"q": "Windows operating system kis company ka hai?", "correct": "Microsoft", "wrong": ["Apple", "Google", "Linux"]},
    {"q": "RAM ka full form kya hai?", "correct": "Random Access Memory", "wrong": ["Read Access Memory", "Real Action Memory", "Rapid Access Memory"]},
    {"q": "Mahabharat ke rachayita parampara ke anusaar kaun maane jaate hain?", "correct": "Ved Vyas", "wrong": ["Valmiki", "Tulsidas", "Kalidas"]},
    {"q": "Australia ki rajdhani kya hai?", "correct": "Canberra", "wrong": ["Sydney", "Melbourne", "Perth"]},
]


def make_math_question():
    a = random.randint(10, 99)
    b = random.randint(10, 99)
    answer = a + b
    wrong_options = set()
    while len(wrong_options) < 3:
        candidate = answer + random.choice([-25, -20, -15, -10, -7, -5, 5, 7, 10, 15, 20, 25])
        if candidate != answer and candidate >= 0:
            wrong_options.add(candidate)
    options = [str(answer)] + [str(value) for value in wrong_options]
    random.shuffle(options)
    return {
        "q": f"Calculate: {a} + {b} = ?",
        "options": options,
        "ans": options.index(str(answer)),
    }


def build_question_pool():
    pool = []
    for item in REAL_QUESTIONS:
        options = [item["correct"]] + item["wrong"][:]
        random.shuffle(options)
        pool.append({
            "q": item["q"],
            "options": options,
            "ans": options.index(item["correct"]),
        })
    pool.extend(make_math_question() for _ in range(10))
    return pool


def prepare_questions(num=9):
    pool = build_question_pool()
    return random.sample(pool, min(num, len(pool)))


def public_question(question):
    """Return a question without exposing its correct answer index."""
    return {"q": question["q"], "options": question["options"][:]}


def get_owned_game(data):
    game_id = data.get("game_id") if isinstance(data, dict) else None
    player_id = session.get("player_id")
    if not isinstance(game_id, str) or not player_id:
        return None
    with games_lock:
        game = games.get(game_id)
        if game and game["player_id"] == player_id:
            return game
    return None


def earned_prize(question_index):
    if question_index <= 0:
        return "₹ 0"
    return PRIZES[min(question_index - 1, len(PRIZES) - 1)]


@app.route("/")
def home():
    return render_template_string(HTML_CODE)


@app.route("/api/start", methods=["POST"])
def start_game():
    if "player_id" not in session:
        session["player_id"] = secrets.token_urlsafe(18)

    questions = prepare_questions(len(PRIZES))
    game_id = secrets.token_urlsafe(24)
    game = {
        "player_id": session["player_id"],
        "questions": questions,
        "current_q": 0,
        "lifelines": STARTING_LIFELINES.copy(),
        "status": "active",
        "created_at": time.time(),
    }

    with games_lock:
        # Remove old games periodically so a long-running test server does not
        # keep every abandoned game in memory forever.
        cutoff = time.time() - (4 * 60 * 60)
        old_ids = [gid for gid, item in games.items() if item["created_at"] < cutoff]
        for gid in old_ids:
            games.pop(gid, None)
        games[game_id] = game

    return jsonify({
        "status": "success",
        "game_id": game_id,
        "questions": [public_question(q) for q in questions],
        "lifelines": game["lifelines"],
    })


@app.route("/api/check", methods=["POST"])
def check_answer():
    data = request.get_json(silent=True) or {}
    game = get_owned_game(data)
    if not game:
        return jsonify({"status": "error", "message": "Game session nahi mili. Naya game shuru karein."}), 404

    q_idx = data.get("q_idx")
    selected = data.get("selected")
    if type(q_idx) is not int or type(selected) is not int or selected not in range(4):
        return jsonify({"status": "error", "message": "Invalid answer data."}), 400

    with games_lock:
        if game["status"] != "active":
            return jsonify({"status": "error", "message": "Ye game ab active nahi hai."}), 409
        if q_idx != game["current_q"] or q_idx not in range(len(game["questions"])):
            return jsonify({"status": "error", "message": "Question update ho chuka hai. Page refresh karein."}), 409

        correct_idx = game["questions"][q_idx]["ans"]
        is_correct = selected == correct_idx
        if is_correct:
            game["current_q"] += 1
            completed = game["current_q"] >= len(game["questions"])
            if completed:
                game["status"] = "won"
            return jsonify({
                "status": "success",
                "correct": True,
                "correct_idx": correct_idx,
                "current_q": game["current_q"],
                "completed": completed,
            })

        game["status"] = "lost"
        return jsonify({
            "status": "success",
            "correct": False,
            "correct_idx": correct_idx,
            "completed": True,
            "won_amount": earned_prize(game["current_q"]),
        })


@app.route("/api/lifeline", methods=["POST"])
def use_lifeline():
    data = request.get_json(silent=True) or {}
    game = get_owned_game(data)
    if not game:
        return jsonify({"status": "error", "message": "Game session nahi mili."}), 404

    lifeline_type = data.get("type")
    q_idx = data.get("q_idx")
    if lifeline_type not in STARTING_LIFELINES or type(q_idx) is not int:
        return jsonify({"status": "error", "message": "Invalid lifeline request."}), 400

    with games_lock:
        if game["status"] != "active" or q_idx != game["current_q"]:
            return jsonify({"status": "error", "message": "Abhi ye lifeline use nahi ho sakti."}), 409
        if game["lifelines"].get(lifeline_type, 0) <= 0:
            return jsonify({"status": "error", "message": "Ye lifeline pehle hi use ho chuki hai."}), 400

        question = game["questions"][q_idx]
        correct_idx = question["ans"]
        result = {"status": "success", "type": lifeline_type}

        if lifeline_type == "5050":
            wrong_indices = [i for i in range(4) if i != correct_idx]
            random.shuffle(wrong_indices)
            result["wrong_indices"] = wrong_indices[:2]

        elif lifeline_type == "audience":
            percentages = [0, 0, 0, 0]
            for option_idx in range(4):
                if option_idx != correct_idx:
                    percentages[option_idx] = random.randint(2, 12)
            percentages[correct_idx] = 100 - sum(percentages)
            result["percentages"] = percentages

        elif lifeline_type == "phone":
            # A simulated phone-a-friend hint; it is not a real phone call.
            if random.random() < 0.80:
                suggested_idx = correct_idx
            else:
                suggested_idx = random.choice([i for i in range(4) if i != correct_idx])
            result["suggested_idx"] = suggested_idx

        elif lifeline_type == "flip":
            unused = [q for q in build_question_pool() if q["q"] != question["q"]]
            replacement = random.choice(unused)
            game["questions"][q_idx] = replacement
            result["question"] = public_question(replacement)

        game["lifelines"][lifeline_type] -= 1
        result["lifelines"] = game["lifelines"].copy()
        return jsonify(result)


@app.route("/api/timeout", methods=["POST"])
def timeout_game():
    data = request.get_json(silent=True) or {}
    game = get_owned_game(data)
    if not game:
        return jsonify({"status": "error", "message": "Game session nahi mili."}), 404
    q_idx = data.get("q_idx")
    with games_lock:
        if game["status"] == "active" and q_idx == game["current_q"]:
            game["status"] = "lost"
        return jsonify({"status": "success", "won_amount": earned_prize(game["current_q"])})


@app.route("/api/quit", methods=["POST"])
def quit_game():
    data = request.get_json(silent=True) or {}
    game = get_owned_game(data)
    if not game:
        return jsonify({"status": "error", "message": "Game session nahi mili."}), 404
    with games_lock:
        if game["status"] == "active":
            game["status"] = "quit"
        return jsonify({"status": "success", "won_amount": earned_prize(game["current_q"])})


HTML_CODE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KBC Pro</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Teko:wght@400;600;700&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: radial-gradient(circle at center, #0a1128 0%, #000 100%);
            color: #fff; min-height: 100vh; display: flex; justify-content: center;
            align-items: center; font-family: 'Teko', Arial, sans-serif; padding: 12px;
        }
        .game-container {
            position: relative; width: 100%; max-width: 1100px; min-height: 650px;
            height: min(850px, calc(100vh - 24px)); display: flex;
            background: rgba(10, 15, 35, .94); border: 2px solid #f1c40f;
            border-radius: 20px; overflow: hidden;
        }
        .hidden { display: none !important; }
        .main-area { flex: 1; min-width: 0; display: flex; flex-direction: column; padding: 20px; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 18px; }
        .quit-btn { background: rgba(231,76,60,.2); color: #ff7770; border: 1px solid #e74c3c; padding: 7px 20px; border-radius: 20px; font-size: 21px; cursor: pointer; }
        .timer-box { width: 66px; height: 66px; flex: 0 0 66px; display: flex; justify-content: center; align-items: center; font-size: 39px; color: #f1c40f; border: 3px solid #f1c40f; border-radius: 50%; }
        .lifelines { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; }
        .lifeline-btn { min-width: 66px; min-height: 58px; padding: 5px 12px; border-radius: 14px; background: rgba(255,255,255,.06); border: 2px solid #3498db; color: #fff; font-family: inherit; font-size: 20px; cursor: pointer; }
        .lifeline-btn span { color: #f1c40f; display: block; font-size: 15px; line-height: 1; }
        .lifeline-btn:disabled { opacity: .35; cursor: not-allowed; }
        .message { min-height: 28px; color: #f1c40f; text-align: center; font-size: 18px; margin-bottom: 4px; }
        .quiz-area { flex: 1; display: flex; flex-direction: column; justify-content: center; min-height: 0; }
        .question-box { background: rgba(0,0,0,.72); border: 2px solid #f1c40f; border-radius: 28px; padding: 20px; text-align: center; font-size: clamp(23px, 3vw, 31px); margin-bottom: 24px; overflow-wrap: anywhere; }
        .options { display: grid; grid-template-columns: 1fr 1fr; gap: 13px; }
        .option { width: 100%; min-height: 62px; background: rgba(255,255,255,.06); border: 2px solid #555; border-radius: 18px; padding: 12px 16px; color: #fff; font-family: inherit; font-size: 22px; text-align: left; cursor: pointer; display: flex; align-items: center; gap: 12px; overflow-wrap: anywhere; }
        .option span { color: #f1c40f; font-weight: 700; font-size: 25px; }
        .option:disabled { cursor: default; }
        .option.correct { background: #2ecc71 !important; border-color: #2ecc71; color: #07150c; }
        .option.correct span { color: #07150c; }
        .option.wrong { background: #e74c3c !important; border-color: #e74c3c; color: #fff; }
        .option.hidden { display: none !important; }
        .money-ladder { width: 230px; flex: 0 0 230px; background: rgba(0,0,0,.55); border-left: 1px solid rgba(241,196,15,.3); padding: 16px; display: flex; flex-direction: column-reverse; justify-content: flex-start; overflow-y: auto; }
        .ladder-item { display: flex; justify-content: space-between; gap: 8px; padding: 7px 10px; color: #888; font-size: 19px; border-radius: 5px; margin-bottom: 3px; }
        .ladder-item.active { background: #f1c40f; color: #000; font-weight: 700; }
        .overlay { position: absolute; inset: 0; width: 100%; height: 100%; background: rgba(0,0,0,.96); display: flex; flex-direction: column; justify-content: center; align-items: center; z-index: 100; text-align: center; padding: 24px; }
        .overlay h1 { font-size: clamp(42px, 8vw, 68px); color: #f1c40f; }
        .overlay p { color: #bbb; font-size: 22px; }
        .btn { background: #f1c40f; color: #000; border: 0; padding: 12px 36px; font-family: inherit; font-size: 26px; font-weight: 700; border-radius: 30px; cursor: pointer; margin: 12px; }
        @media (max-width: 760px) {
            body { padding: 0; }
            .game-container { height: 100vh; min-height: 540px; border-radius: 0; }
            .money-ladder { display: none !important; }
            .main-area { padding: 14px; }
            .options { grid-template-columns: 1fr; gap: 9px; }
            .option { min-height: 52px; padding: 9px 13px; }
            .question-box { margin-bottom: 16px; padding: 16px; }
        }
        @media (max-height: 650px) {
            .game-container { min-height: 0; height: calc(100vh - 12px); }
            .main-area { padding: 10px; }
            .top-bar { margin-bottom: 8px; }
            .timer-box { width: 54px; height: 54px; flex-basis: 54px; font-size: 31px; }
            .lifelines { margin-bottom: 6px; }
            .lifeline-btn { min-height: 46px; }
            .question-box { padding: 12px; margin-bottom: 10px; }
            .option { min-height: 46px; padding: 7px 10px; }
        }
    </style>
</head>
<body>
<div class="game-container">
    <div class="overlay" id="startScreen">
        <h1>KBC Pro</h1>
        <p>Welcome to the Quiz Challenge</p>
        <button class="btn" id="startBtn" onclick="startGame()">START GAME</button>
    </div>

    <div class="overlay hidden" id="loadingScreen">
        <div class="spinner"></div>
        <h1 style="font-size:30px;color:#fff;">Please Wait...</h1>
        <p id="loadingText">Game shuru ho raha hai...</p>
        <button class="btn hidden" id="retryBtn" onclick="startGame()">TRY AGAIN</button>
    </div>

    <div class="main-area hidden" id="mainGameArea">
        <div class="top-bar">
            <button class="quit-btn" onclick="quitGame()">Quit</button>
            <div class="timer-box" id="timerDisplay">45</div>
        </div>
        <div class="lifelines">
            <button class="lifeline-btn" id="life-5050" onclick="useLifeline('5050')">50:50<span id="count-5050">1 left</span></button>
            <button class="lifeline-btn" id="life-audience" onclick="useLifeline('audience')">Audience<span id="count-audience">1 left</span></button>
            <button class="lifeline-btn" id="life-phone" onclick="useLifeline('phone')">Phone<span id="count-phone">1 left</span></button>
            <button class="lifeline-btn" id="life-flip" onclick="useLifeline('flip')">Flip<span id="count-flip">1 left</span></button>
        </div>
        <div class="message" id="messageBox" aria-live="polite"></div>
        <div class="quiz-area">
            <div class="question-box" id="questionText">Loading...</div>
            <div class="options" id="optionsContainer"></div>
        </div>
    </div>

    <div class="money-ladder hidden" id="moneyLadder"></div>

    <div class="overlay hidden" id="gameOverScreen">
        <h1 id="endTitle">GAME OVER</h1>
        <p id="endMessage">You won:</p>
        <p id="finalAmount" style="color:#2ecc71;font-size:42px;">₹0</p>
        <button class="btn" onclick="location.reload()">PLAY AGAIN</button>
    </div>
</div>

<script>
    const prizes = ["₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh", "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE"];
    let currentQ = 0;
    let gameQuestions = [];
    let gameId = null;
    let timeLeft = 45;
    let timerInterval = null;
    let timerDeadline = null;
    let answerPending = false;
    let lifelineCounts = {};

    async function postJSON(url, payload) {
        const response = await fetch(url, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(payload)
        });
        let data;
        try { data = await response.json(); }
        catch (_) { throw new Error("Server se sahi response nahi mila."); }
        if (!response.ok || data.status === "error") {
            throw new Error(data.message || "Request complete nahi hui.");
        }
        return data;
    }

    function setMessage(message) {
        document.getElementById("messageBox").textContent = message || "";
    }

    async function startGame() {
        stopTimer();
        document.getElementById("startScreen").classList.add("hidden");
        document.getElementById("gameOverScreen").classList.add("hidden");
        document.getElementById("loadingScreen").classList.remove("hidden");
        document.getElementById("loadingText").textContent = "Game server se connect ho raha hai...";
        document.getElementById("retryBtn").classList.add("hidden");
        document.getElementById("startBtn").disabled = true;

        try {
            const data = await postJSON("/api/start", {});
            if (!data.questions || data.questions.length !== prizes.length || !data.game_id) {
                throw new Error("Server se questions sahi format mein nahi aaye.");
            }
            gameId = data.game_id;
            gameQuestions = data.questions;
            lifelineCounts = data.lifelines || {};
            currentQ = 0;
            answerPending = false;
            document.getElementById("loadingScreen").classList.add("hidden");
            document.getElementById("mainGameArea").classList.remove("hidden");
            document.getElementById("moneyLadder").classList.remove("hidden");
            buildLadder();
            updateLifelineButtons();
            loadQuestion(true);
        } catch (error) {
            document.getElementById("loadingText").textContent = "Connection problem: " + error.message;
            document.getElementById("retryBtn").classList.remove("hidden");
        } finally {
            document.getElementById("startBtn").disabled = false;
        }
    }

    function buildLadder() {
        const ladder = document.getElementById("moneyLadder");
        ladder.innerHTML = "";
        prizes.forEach((prize, index) => {
            const item = document.createElement("div");
            item.className = "ladder-item";
            item.id = "ladder-" + index;
            const number = document.createElement("span");
            number.textContent = String(index + 1);
            const amount = document.createElement("span");
            amount.textContent = prize;
            item.append(number, amount);
            ladder.appendChild(item);
        });
    }

    function updateLifelineButtons() {
        ["5050", "audience", "phone", "flip"].forEach(type => {
            const count = Number(lifelineCounts[type] || 0);
            const button = document.getElementById("life-" + type);
            const countLabel = document.getElementById("count-" + type);
            countLabel.textContent = count + (count === 1 ? " left" : " left");
            button.disabled = count <= 0 || answerPending;
        });
    }

    function setOptionsDisabled(disabled) {
        document.querySelectorAll(".option").forEach(button => { button.disabled = disabled; });
        updateLifelineButtons();
    }

    function loadQuestion(resetTimer) {
        if (currentQ >= prizes.length) {
            finishGame(true, prizes[prizes.length - 1]);
            return;
        }
        const question = gameQuestions[currentQ];
        if (!question || !Array.isArray(question.options) || question.options.length !== 4) {
            finishGame(false, earnedAmount(currentQ));
            setMessage("Question load nahi hua. Game dobara shuru karein.");
            return;
        }

        document.querySelectorAll(".ladder-item").forEach(item => item.classList.remove("active"));
        const activeLadder = document.getElementById("ladder-" + currentQ);
        if (activeLadder) activeLadder.classList.add("active");

        document.getElementById("questionText").textContent = question.q;
        const container = document.getElementById("optionsContainer");
        container.innerHTML = "";
        question.options.forEach((optionText, index) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "option";
            button.id = "opt-" + index;
            const letter = document.createElement("span");
            letter.textContent = String.fromCharCode(65 + index);
            const label = document.createElement("span");
            label.style.color = "inherit";
            label.style.fontSize = "inherit";
            label.style.fontWeight = "400";
            label.textContent = optionText;
            button.append(letter, label);
            button.addEventListener("click", () => checkAnswer(index, button));
            container.appendChild(button);
        });

        answerPending = false;
        setOptionsDisabled(false);
        setMessage("");
        if (resetTimer) startTimer(45);
    }

    function stopTimer() {
        if (timerInterval !== null) clearInterval(timerInterval);
        timerInterval = null;
        timerDeadline = null;
    }

    function startTimer(seconds) {
        stopTimer();
        timeLeft = Math.max(1, Math.ceil(seconds));
        document.getElementById("timerDisplay").textContent = timeLeft;
        timerDeadline = Date.now() + timeLeft * 1000;
        timerInterval = setInterval(() => {
            timeLeft = Math.max(0, Math.ceil((timerDeadline - Date.now()) / 1000));
            document.getElementById("timerDisplay").textContent = timeLeft;
            if (timeLeft <= 0) {
                stopTimer();
                onTimerExpired();
            }
        }, 200);
    }

    function pauseTimer() {
        if (timerDeadline !== null) {
            timeLeft = Math.max(0, Math.ceil((timerDeadline - Date.now()) / 1000));
        }
        stopTimer();
    }

    async function checkAnswer(index, selectedButton) {
        if (answerPending || !gameId) return;
        answerPending = true;
        pauseTimer();
        setOptionsDisabled(true);
        setMessage("Answer check ho raha hai...");

        try {
            const data = await postJSON("/api/check", {game_id: gameId, q_idx: currentQ, selected: index});
            setMessage("");
            if (data.correct) {
                selectedButton.classList.add("correct");
                setTimeout(() => {
                    if (data.completed) {
                        finishGame(true, prizes[prizes.length - 1]);
                    } else {
                        currentQ = data.current_q;
                        loadQuestion(true);
                    }
                }, 1100);
            } else {
                selectedButton.classList.add("wrong");
                const correctButton = document.getElementById("opt-" + data.correct_idx);
                if (correctButton) correctButton.classList.add("correct");
                setTimeout(() => finishGame(false, data.won_amount || earnedAmount(currentQ)), 1700);
            }
        } catch (error) {
            answerPending = false;
            setOptionsDisabled(false);
            setMessage("Network problem: " + error.message + " — dobara try karein.");
            if (timeLeft > 0) startTimer(timeLeft);
            else onTimerExpired();
        }
    }

    async function useLifeline(type) {
        if (answerPending || !gameId || Number(lifelineCounts[type] || 0) <= 0) return;
        const button = document.getElementById("life-" + type);
        button.disabled = true;
        try {
            const data = await postJSON("/api/lifeline", {game_id: gameId, type: type, q_idx: currentQ});
            lifelineCounts = data.lifelines || lifelineCounts;
            updateLifelineButtons();

            if (type === "5050") {
                data.wrong_indices.forEach(index => {
                    const option = document.getElementById("opt-" + index);
                    if (option) option.classList.add("hidden");
                });
                setMessage("50:50 lifeline use ho gayi.");
            } else if (type === "audience") {
                const lines = data.percentages.map((value, index) => String.fromCharCode(65 + index) + ": " + value + "%");
                setMessage("Audience poll — " + lines.join(" | "));
            } else if (type === "phone") {
                setMessage("Phone-a-friend ka suggestion: Option " + String.fromCharCode(65 + data.suggested_idx));
            } else if (type === "flip") {
                gameQuestions[currentQ] = data.question;
                loadQuestion(false);
                setMessage("Question change kar diya gaya hai. Timer wahi rahega.");
            }
        } catch (error) {
            button.disabled = false;
            setMessage("Lifeline error: " + error.message);
            updateLifelineButtons();
        }
    }

    async function onTimerExpired() {
        if (answerPending || !gameId) return;
        answerPending = true;
        setOptionsDisabled(true);
        setMessage("Time up!");
        try {
            const data = await postJSON("/api/timeout", {game_id: gameId, q_idx: currentQ});
            finishGame(false, data.won_amount || earnedAmount(currentQ));
        } catch (_) {
            finishGame(false, earnedAmount(currentQ));
        }
    }

    async function quitGame() {
        if (!confirm("Kya aap game chhodna chahte hain?")) return;
        pauseTimer();
        answerPending = true;
        setOptionsDisabled(true);
        let amount = earnedAmount(currentQ);
        try {
            const data = await postJSON("/api/quit", {game_id: gameId});
            amount = data.won_amount || amount;
        } catch (_) {}
        finishGame(false, amount);
    }

    function earnedAmount(questionIndex) {
        if (questionIndex <= 0) return "₹ 0";
        return prizes[Math.min(questionIndex - 1, prizes.length - 1)];
    }

    function finishGame(won, amount) {
        stopTimer();
        answerPending = true;
        document.getElementById("mainGameArea").classList.add("hidden");
        document.getElementById("moneyLadder").classList.add("hidden");
        document.getElementById("gameOverScreen").classList.remove("hidden");
        document.getElementById("endTitle").textContent = won ? "YOU WON!" : "GAME OVER";
        document.getElementById("endTitle").style.color = won ? "#f1c40f" : "#e74c3c";
        document.getElementById("endMessage").textContent = won ? "Congratulations! Your prize:" : "You won:";
        document.getElementById("finalAmount").textContent = amount || "₹ 0";
    }
</script>
</body>
</html>
"""


if __name__ == "__main__":
    # debug=False is safer than running Flask's interactive debugger.
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
