from flask import Flask, request, jsonify, render_template_string
import random
import json
import os
import google.generativeai as genai

app = Flask(__name__)

# --- GEMINI AI CONFIGURATION ---
# (Aapki API key yahan add hai)
genai.configure(api_key=os.environ.get("GEMINI_API_KEY", "AQ.Ab8RN6LOXRDy_5TcYm41Cgw8f_9x9qoqFTwZRnlewAbh1Cqyiw"))

# --- DATABASE (Memory based for instant play) ---
users = {
    "player1": {"coins": 500, "tickets": 1, "lifelines": {"5050": 1, "audience": 1, "phone": 1, "flip": 1}}
}

active_answers = {}

# --- PRO QUESTION BANK ---
REAL_QUESTIONS = [
    {"q": "Bharat ki rajdhani kya hai?", "correct": "New Delhi", "wrong": ["Mumbai", "Kolkata", "Chennai"]},
    {"q": "Sabse bada mahasagar kaunsa hai?", "correct": "Pacific Ocean", "wrong": ["Atlantic Ocean", "Indian Ocean", "Arctic Ocean"]},
    {"q": "Pani ka rasayanik sutra kya hai?", "correct": "H2O", "wrong": ["CO2", "O2", "NaCl"]},
    {"q": "HTML ka full form kya hai?", "correct": "Hyper Text Markup Language", "wrong": ["High Text Language", "Hyper Tabular", "Home Tool"]},
    {"q": "Bharat ko azaadi kab mili?", "correct": "1947", "wrong": ["1945", "1950", "1942"]},
    {"q": "Duniya ka sabse uncha parvat kaunsa hai?", "correct": "Mount Everest", "wrong": ["K2", "Kanchenjunga", "Makalu"]},
    {"q": "Sabse tez daudne wala jaanwar kaunsa hai?", "correct": "Cheetah", "wrong": ["Sher", "Ghoda", "Kutta"]},
    {"q": "Maanav sharir mein kitni haddiyan hoti hain?", "correct": "206", "wrong": ["200", "210", "250"]},
    {"q": "Surya se sabse nazdeek grah kaunsa hai?", "correct": "Mercury", "wrong": ["Earth", "Venus", "Mars"]},
    {"q": "Taj Mahal kis sheher mein hai?", "correct": "Agra", "wrong": ["Delhi", "Jaipur", "Lucknow"]},
    {"q": "1 KB mein kitne Bytes hote hain?", "correct": "1024", "wrong": ["1000", "512", "2048"]},
    {"q": "Bijli ka aavishkar kisne kiya?", "correct": "Benjamin Franklin", "wrong": ["Newton", "Nikola Tesla", "Einstein"]}
]

def prepare_questions(num=15):
    pool = []
    for q_data in REAL_QUESTIONS:
        opts = [q_data['correct']] + q_data['wrong']
        random.shuffle(opts)
        ans_idx = opts.index(q_data['correct'])
        pool.append({"q": q_data['q'], "options": opts, "ans": ans_idx})
    
    # Add dynamic math to ensure enough questions
    for _ in range(5):
        a, b = random.randint(10, 99), random.randint(10, 99)
        ans = a + b
        opts = [str(ans), str(ans+random.randint(1,10)), str(ans-random.randint(1,10)), str(ans+20)]
        random.shuffle(opts)
        pool.append({"q": f"Calculate: {a} + {b} = ?", "options": opts, "ans": opts.index(str(ans))})
        
    return random.sample(pool, min(num, len(pool)))

HTML_CODE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>KBC Pro Max</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Teko:wght@400;600;700&family=Inter:wght@400;600&display=swap');
        
        * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
        body { background: #02040a; color: white; height: 100vh; display: flex; justify-content: center; align-items: center; overflow: hidden; font-family: 'Inter', sans-serif; background: radial-gradient(circle at center, #0a1128 0%, #000000 100%); }
        
        /* Glassmorphism Container */
        .game-container { position: relative; width: 100%; max-width: 1000px; height: 100vh; max-height: 850px; display: flex; background: rgba(10, 15, 35, 0.7); backdrop-filter: blur(15px); border: 2px solid #f1c40f; border-radius: 20px; overflow: hidden; box-shadow: 0 0 50px rgba(241, 196, 15, 0.2); }
        
        /* Main Play Area */
        .main-area { flex: 1; display: flex; flex-direction: column; padding: 20px; position: relative; }
        
        /* Top Bar */
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .quit-btn { background: rgba(231, 76, 60, 0.2); color: #e74c3c; border: 1px solid #e74c3c; padding: 8px 20px; border-radius: 20px; font-weight: 600; cursor: pointer; transition: 0.3s; }
        .quit-btn:hover { background: #e74c3c; color: white; }
        
        .timer-box { position: relative; width: 70px; height: 70px; display: flex; justify-content: center; align-items: center; font-family: 'Teko', sans-serif; font-size: 36px; font-weight: 700; color: #f1c40f; border: 3px solid #f1c40f; border-radius: 50%; box-shadow: 0 0 20px rgba(241, 196, 15, 0.4); }
        .timer-box.warning { color: #e74c3c; border-color: #e74c3c; animation: pulseRed 0.5s infinite alternate; }
        @keyframes pulseRed { from { transform: scale(1); } to { transform: scale(1.1); } }

        /* Lifelines */
        .lifelines { display: flex; gap: 15px; margin-bottom: 20px; }
        .lifeline-btn { width: 60px; height: 60px; border-radius: 50%; background: rgba(255,255,255,0.05); border: 2px solid #3498db; color: #3498db; font-size: 20px; font-weight: bold; display: flex; flex-direction: column; justify-content: center; align-items: center; cursor: pointer; transition: 0.3s; }
        .lifeline-btn span { font-size: 12px; color: #f1c40f; }
        .lifeline-btn:hover { background: rgba(52, 152, 219, 0.2); transform: translateY(-3px); box-shadow: 0 5px 15px rgba(52,152,219,0.4); }
        .lifeline-btn:disabled { opacity: 0.3; pointer-events: none; border-color: #555; color: #555; }
        .lifeline-btn.flip { border-color: #9b59b6; color: #9b59b6; }
        .lifeline-btn.flip:hover { background: rgba(155, 89, 182, 0.2); }

        /* Quiz Area */
        .quiz-area { flex: 1; display: flex; flex-direction: column; justify-content: center; }
        .question-box { background: linear-gradient(90deg, rgba(0,0,0,0.6), rgba(26, 42, 108, 0.6), rgba(0,0,0,0.6)); border: 2px solid #f1c40f; border-radius: 50px; padding: 30px; text-align: center; font-family: 'Teko', sans-serif; font-size: 28px; margin-bottom: 30px; box-shadow: 0 0 30px rgba(241, 196, 15, 0.2); }
        
        .options { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
        .option { background: rgba(255,255,255,0.03); border: 2px solid #444; border-radius: 40px; padding: 15px 20px; font-size: 20px; cursor: pointer; display: flex; align-items: center; transition: 0.3s; font-family: 'Teko', sans-serif; }
        .option:hover { border-color: #f1c40f; background: rgba(241, 196, 15, 0.1); transform: scale(1.02); }
        .option span { color: #f1c40f; margin-right: 15px; font-weight: 700; font-size: 24px; }
        .option.correct { background: #2ecc71 !important; border-color: #fff; color: #000; box-shadow: 0 0 30px #2ecc71; }
        .option.wrong { background: #e74c3c !important; border-color: #fff; color: #fff; box-shadow: 0 0 30px #e74c3c; }
        .option.hidden { visibility: hidden; opacity: 0; }

        /* Money Ladder */
        .money-ladder { width: 220px; background: rgba(0,0,0,0.5); border-left: 1px solid rgba(241, 196, 15, 0.3); padding: 15px; display: flex; flex-direction: column-reverse; justify-content: flex-start; overflow-y: auto; }
        .ladder-item { display: flex; justify-content: space-between; padding: 6px 10px; color: #666; font-family: 'Teko', sans-serif; font-size: 18px; border-radius: 5px; margin-bottom: 2px; }
        .ladder-item.active { background: #f1c40f; color: #000; font-weight: bold; transform: scale(1.05); box-shadow: 0 0 15px #f1c40f; }
        .ladder-item.milestone { color: #2ecc71; }
        .ladder-item.milestone.active { background: #2ecc71; color: #000; }

        /* Overlays (Menus) */
        .overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.9); backdrop-filter: blur(10px); display: flex; flex-direction: column; justify-content: center; align-items: center; z-index: 100; text-align: center; }
        .overlay h1 { font-family: 'Teko', sans-serif; font-size: 60px; color: #f1c40f; margin-bottom: 10px; text-shadow: 0 0 30px #f1c40f; }
        .overlay p { font-size: 20px; color: #aaa; margin-bottom: 30px; }
        .btn { background: linear-gradient(45deg, #f1c40f, #f39c12); color: #000; border: none; padding: 15px 40px; font-size: 22px; font-family: 'Teko', sans-serif; font-weight: 700; border-radius: 30px; cursor: pointer; box-shadow: 0 5px 20px rgba(241, 196, 15, 0.4); transition: 0.3s; margin: 10px; }
        .btn:hover { transform: translateY(-3px); box-shadow: 0 8px 25px rgba(241, 196, 15, 0.6); }
        .btn:disabled { background: #444; color: #888; box-shadow: none; transform: none; cursor: not-allowed; }

        /* Ads Overlay */
        #adScreen { display: none; background: #000; z-index: 200; }
        .ad-timer { font-family: 'Teko', sans-serif; font-size: 80px; color: #fff; margin: 20px 0; }

        @media (max-width: 768px) {
            .money-ladder { display: none; }
            .options { grid-template-columns: 1fr; }
            .overlay h1 { font-size: 40px; }
        }
    </style>
</head>
<body>

    <div class="game-container">
        
        <!-- 1. Start Menu -->
        <div class="overlay" id="startScreen">
            <h1>KBC Pro Max</h1>
            <p>Experience the Ultimate Quiz Challenge</p>
            <button class="btn" onclick="startGame()">START GAME</button>
            <div style="margin-top: 20px; display: flex; gap: 15px;">
                <button class="btn" style="font-size: 16px; padding: 10px 20px; background: transparent; border: 1px solid #e67e22; color: #e67e22;" onclick="watchAd('coins')">Watch Ad (+200 Coins)</button>
                <button class="btn" style="font-size: 16px; padding: 10px 20px; background: transparent; border: 1px solid #3498db; color: #3498db;" onclick="watchAd('lifeline')">Watch Ad (+1 Lifeline)</button>
            </div>
            <p style="margin-top: 20px; font-size: 14px;">Coins: <span id="menuCoins" style="color:#f1c40f; font-weight:bold;">0</span> | Tickets: <span id="menuTickets" style="color:#f1c40f; font-weight:bold;">0</span></p>
        </div>

        <!-- 2. Main Game Area -->
        <div class="main-area hidden" id="mainGameArea">
            <div class="top-bar">
                <button class="quit-btn" onclick="quitGame()">Quit</button>
                <div class="timer-box" id="timerDisplay">45</div>
            </div>

            <div class="lifelines">
                <button class="lifeline-btn" id="ll5050" onclick="useLifeline('5050')">50:50 <span id="count5050">0</span></button>
                <button class="lifeline-btn" id="llAudience" onclick="useLifeline('audience')">👥 <span id="countAudience">0</span></button>
                <button class="lifeline-btn" id="llPhone" onclick="useLifeline('phone')">📞 <span id="countPhone">0</span></button>
                <button class="lifeline-btn flip" id="llFlip" onclick="useLifeline('flip')">🔄 <span id="countFlip">0</span></button>
            </div>

            <div class="quiz-area">
                <div class="question-box" id="questionText">Loading...</div>
                <div class="options" id="optionsContainer"></div>
            </div>
        </div>

        <!-- Money Ladder -->
        <div class="money-ladder hidden" id="moneyLadder"></div>

        <!-- 3. Game Over Screen -->
        <div class="overlay hidden" id="gameOverScreen">
            <h1 style="color: #e74c3c; text-shadow: 0 0 30px #e74c3c;">GAME OVER</h1>
            <p>You won: <span id="finalAmount" style="color:#2ecc71; font-size:30px; font-weight:bold;">₹0</span></p>
            <button class="btn" onclick="location.reload()">Play Again</button>
        </div>

        <!-- 4. In-App Ad Screen -->
        <div class="overlay" id="adScreen">
            <h1 style="color:#fff;">Advertisement</h1>
            <div class="ad-timer" id="adTimer">15</div>
            <button class="btn" id="claimAdBtn" style="display: none;" onclick="claimReward()">Claim Reward</button>
        </div>

    </div>

    <script>
        // --- AUDIO ENGINE (Web Audio API) ---
        let audioCtx;
        function initAudio() {
            if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
        function playSound(type) {
            if(!audioCtx) return;
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();
            osc.connect(gain);
            gain.connect(audioCtx.destination);

            if(type === 'tick') {
                osc.type = 'square';
                osc.frequency.value = 800;
                gain.gain.setValueAtTime(0.05, audioCtx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.1);
                osc.start(); osc.stop(audioCtx.currentTime + 0.1);
            } else if(type === 'correct') {
                osc.type = 'sine';
                osc.frequency.value = 600;
                gain.gain.setValueAtTime(0.1, audioCtx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.5);
                osc.start(); osc.stop(audioCtx.currentTime + 0.5);
            } else if(type === 'wrong') {
                osc.type = 'sawtooth';
                osc.frequency.value = 150;
                gain.gain.setValueAtTime(0.2, audioCtx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.5);
                osc.start(); osc.stop(audioCtx.currentTime + 0.5);
            }
        }

        // --- GAME LOGIC ---
        const user = "player1";
        let currentQ = 0;
        let gameQuestions = [];
        let timeLeft = 45;
        let timerInterval;
        let userData = {};
        let adAction = "";
        let adInterval;

        const prizes = ["₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh", "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE"];

        function fetchData() {
            return fetch('/api/get_data/' + user).then(r => r.json()).then(data => {
                userData = data;
                if(document.getElementById('menuCoins')) {
                    document.getElementById('menuCoins').innerText = data.coins;
                    document.getElementById('menuTickets').innerText = data.tickets;
                    document.getElementById('count5050').innerText = data.lifelines['5050'];
                    document.getElementById('countAudience').innerText = data.lifelines['audience'];
                    document.getElementById('countPhone').innerText = data.lifelines['phone'];
                    document.getElementById('countFlip').innerText = data.lifelines['flip'];
                }
            });
        }

        async function startGame() {
            initAudio();
            await fetchData();
            let res = await fetch('/api/start', {method: 'POST'});
            let data = await res.json();
            
            gameQuestions = data.questions;
            currentQ = 0;

            document.getElementById('startScreen').classList.add('hidden');
            document.getElementById('mainGameArea').classList.remove('hidden');
            document.getElementById('moneyLadder').classList.remove('hidden');
            
            buildLadder();
            loadQuestion();
        }

        function buildLadder() {
            let ladder = document.getElementById('moneyLadder');
            ladder.innerHTML = "";
            prizes.forEach((p, i) => {
                let div = document.createElement('div');
                div.className = "ladder-item";
                if(i === prizes.length - 1) div.classList.add('milestone');
                div.innerHTML = `<span>${i+1}</span> <span>${p}</span>`;
                div.id = "ladder-" + i;
                ladder.appendChild(div);
            });
        }

        function loadQuestion() {
            if(currentQ >= prizes.length) { winGame(); return; }
            
            document.querySelectorAll('.ladder-item').forEach(el => el.classList.remove('active'));
            document.getElementById(`ladder-${currentQ}`).classList.add('active');

            let q = gameQuestions[currentQ];
            document.getElementById('questionText').innerText = q.q;
            
            let optCont = document.getElementById('optionsContainer');
            optCont.innerHTML = "";
            
            const letters = ["A", "B", "C", "D"];
            q.options.forEach((opt, i) => {
                let div = document.createElement('div');
                div.className = "option";
                div.id = "opt-" + i;
                div.innerHTML = `<span>${letters[i]}</span> ${opt}`;
                div.onclick = () => checkAnswer(i, div);
                optCont.appendChild(div);
            });

            timeLeft = 45;
            document.getElementById('timerDisplay').innerText = timeLeft;
            document.getElementById('timerDisplay').classList.remove('warning');
            
            clearInterval(timerInterval);
            timerInterval = setInterval(() => {
                timeLeft--;
                document.getElementById('timerDisplay').innerText = timeLeft;
                if(timeLeft <= 10) {
                    document.getElementById('timerDisplay').classList.add('warning');
                    playSound('tick');
                }
                if(timeLeft <= 0) {
                    clearInterval(timerInterval);
                    gameOver();
                }
            }, 1000);
        }

        async function checkAnswer(idx, el) {
            clearInterval(timerInterval);
            let res = await fetch('/api/check', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({q_idx: currentQ, selected: idx})
            });
            let data = await res.json();

            if(data.correct) {
                el.classList.add('correct');
                playSound('correct');
                setTimeout(() => { currentQ++; loadQuestion(); }, 1500);
            } else {
                el.classList.add('wrong');
                document.getElementById('opt-' + data.correct_idx).classList.add('correct');
                playSound('wrong');
                setTimeout(() => { gameOver(); }, 2000);
            }
        }

        async function useLifeline(type) {
            if(userData.lifelines[type] <= 0) return alert("No lifelines left!");
            
            let res = await fetch('/api/lifeline', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({type: type, q_idx: currentQ})
            });
            let data = await res.json();
            
            if(data.status === "success") {
                fetchData(); // update counts
                if(type === '5050') {
                    data.wrong_indices.forEach(idx => {
                        document.getElementById('opt-' + idx).classList.add('hidden');
                    });
                } else if(type === 'audience') {
                    alert(`Audience says: Option ${data.correct_idx} is correct!`);
                } else if(type === 'phone') {
                    alert(`Friend says: It's option ${data.correct_idx}!`);
                } else if(type === 'flip') {
                    alert("Question Flipped!");
                    loadQuestion(); // Reloads with new question (mock logic)
                }
            }
        }

        // --- ADS SYSTEM ---
        function watchAd(action) {
            adAction = action;
            initAudio();
            
            // Open Adsterra Link
            window.open("https://asiafilm.org/4/23852721a9ede5c4d23ead1ed92dadc3", "_blank");
            
            document.getElementById('adScreen').style.display = "flex";
            document.getElementById('claimAdBtn').style.display = "none";
            
            let t = 15;
            document.getElementById('adTimer').innerText = t;
            
            clearInterval(adInterval);
            adInterval = setInterval(() => {
                t--;
                document.getElementById('adTimer').innerText = t;
                if(t <= 0) {
                    clearInterval(adInterval);
                    document.getElementById('claimAdBtn').style.display = "block";
                }
            }, 1000);
        }

        async function claimReward() {
            document.getElementById('adScreen').style.display = "none";
            let endpoint = adAction === 'coins' ? '/api/reward_coins' : '/api/reward_lifeline';
            await fetch(endpoint, {method: 'POST'});
            fetchData();
            alert("Reward Claimed!");
        }

        // --- GAME OVER / WIN ---
        function gameOver() {
            clearInterval(timerInterval);
            document.getElementById('mainGameArea').classList.add('hidden');
            document.getElementById('moneyLadder').classList.add('hidden');
            document.getElementById('gameOverScreen').classList.remove('hidden');
            
            let won = currentQ === 0 ? "₹ 0" : prizes[currentQ - 1];
            document.getElementById('finalAmount').innerText = won;
        }

        function winGame() {
            clearInterval(timerInterval);
            alert("🏆 YOU WON ₹1 CRORE!");
            gameOver();
        }

        function quitGame() {
            if(confirm("Are you sure you want to quit?")) {
                gameOver();
            }
        }

        window.onload = fetchData;
    </script>
</body>
</html>
"""

# --- BACKEND ROUTES ---
@app.route('/')
def home():
    return render_template_string(HTML_CODE)

@app.route('/api/get_data/<username>', methods=['GET'])
def get_data(username):
    if username in users: return jsonify(users[username])
    return jsonify({"status": "error"})

@app.route('/api/start', methods=['POST'])
def start():
    global active_answers
    qs = prepare_questions(9) # 9 questions for the ladder
    
    # Store correct answers securely on server
    active_answers = {i: q['ans'] for i, q in enumerate(qs)}
    
    # Send questions without answers to frontend
    clean_qs = [{"q": q["q"], "options": q["options"]} for q in qs]
    return jsonify({"status": "success", "questions": clean_qs})

@app.route('/api/check', methods=['POST'])
def check():
    data = request.json
    q_idx = data.get('q_idx')
    selected = data.get('selected')
    
    if q_idx in active_answers:
        correct_idx = active_answers[q_idx]
        return jsonify({
            "correct": selected == correct_idx,
            "correct_idx": correct_idx
        })
    return jsonify({"status": "error"})

@app.route('/api/lifeline', methods=['POST'])
def lifeline():
    data = request.json
    q_type = data.get('type')
    q_idx = data.get('q_idx')
    
    if users["player1"]["lifelines"][q_type] > 0:
        users["player1"]["lifelines"][q_type] -= 1
        correct_idx = active_answers.get(q_idx, 0)
        
        # Return mock data for UI updates
        wrong_indices = [i for i in range(4) if i != correct_idx][:2]
        return jsonify({"status": "success", "correct_idx": correct_idx, "wrong_indices": wrong_indices})
    return jsonify({"status": "error"})

@app.route('/api/reward_coins', methods=['POST'])
def reward_coins():
    users["player1"]["coins"] += 200
    return jsonify({"status": "success"})

@app.route('/api/reward_lifeline', methods=['POST'])
def reward_lifeline():
    import random
    life = random.choice(["5050", "audience", "phone", "flip"])
    users["player1"]["lifelines"][life] += 1
    return jsonify({"status": "success"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
