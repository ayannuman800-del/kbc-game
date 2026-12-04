from flask import Flask, request, jsonify, render_template_string
import random

app = Flask(__name__)

# --- IN-MEMORY DATABASE ---
users = {
    "player1": {
        "coins": 500, 
        "tickets": 1, 
        "lifelines": {"5050": 1, "audience": 1, "phone": 1, "flip": 1}
    }
}

active_answers = {}

# --- 100+ REAL QUESTIONS BANK ---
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
    {"q": "Bijli ka aavishkar kisne kiya?", "correct": "Benjamin Franklin", "wrong": ["Newton", "Nikola Tesla", "Einstein"]},
    {"q": "Duniya ka sabse bada planet kaunsa hai?", "correct": "Jupiter", "wrong": ["Earth", "Saturn", "Neptune"]},
    {"q": "Vayu mein oxygen kitna pratishat hai?", "correct": "21%", "wrong": ["50%", "10%", "78%"]},
    {"q": "Light ki speed kitni hai?", "correct": "3 Lakh km/s", "wrong": ["1 Lakh km/s", "5 Lakh km/s", "10 Lakh km/s"]},
    {"q": "Bharat ka rashtriya pakshi kaunsa hai?", "correct": "Mor", "wrong": ["Kauwa", "Tota", "Kabootar"]},
    {"q": "Windows 11 kis company ka OS hai?", "correct": "Microsoft", "wrong": ["Apple", "Google", "Linux"]},
    {"q": "RAM ka full form kya hai?", "correct": "Random Access Memory", "wrong": ["Read Access Memory", "Real Action Memory", "Rapid Access Memory"]},
    {"q": "Mahabharat kisne likhi thi?", "correct": "Ved Vyas", "wrong": ["Valmiki", "Tulsidas", "Kalidas"]},
    {"q": "Australia ki rajdhani kya hai?", "correct": "Canberra", "wrong": ["Sydney", "Melbourne", "Perth"]}
]

def prepare_questions(num=9):
    pool = []
    for q_data in REAL_QUESTIONS:
        opts = [q_data['correct']] + q_data['wrong']
        random.shuffle(opts)
        ans_idx = opts.index(q_data['correct'])
        pool.append({"q": q_data['q'], "options": opts, "ans": ans_idx})
        
    for _ in range(10):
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
    <title>KBC Ultimate Pro</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Teko:wght@400;600;700&display=swap');
        
        * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
        body { background: #02040a; color: white; height: 100vh; display: flex; justify-content: center; align-items: center; overflow: hidden; font-family: 'Teko', sans-serif; background: radial-gradient(circle at center, #0a1128 0%, #000000 100%); }
        
        .game-container { position: relative; width: 100%; max-width: 1000px; height: 100vh; max-height: 850px; display: flex; background: rgba(10, 15, 35, 0.85); border: 2px solid #f1c40f; border-radius: 20px; overflow: hidden; box-shadow: 0 0 60px rgba(241, 196, 15, 0.2); }
        
        .main-area { flex: 1; display: flex; flex-direction: column; padding: 20px; position: relative; }
        
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .quit-btn { background: rgba(231, 76, 60, 0.2); color: #e74c3c; border: 1px solid #e74c3c; padding: 8px 20px; border-radius: 20px; font-size: 20px; cursor: pointer; transition: 0.3s; font-weight: 600; }
        .quit-btn:hover { background: #e74c3c; color: white; }
        
        .timer-box { width: 70px; height: 70px; display: flex; justify-content: center; align-items: center; font-size: 40px; font-weight: 700; color: #f1c40f; border: 3px solid #f1c40f; border-radius: 50%; box-shadow: 0 0 20px rgba(241, 196, 15, 0.4); transition: 0.3s;}
        .timer-box.warning { color: #e74c3c; border-color: #e74c3c; animation: pulseRed 0.5s infinite alternate; }
        @keyframes pulseRed { from { transform: scale(1); } to { transform: scale(1.1); box-shadow: 0 0 40px #e74c3c; } }

        .lifelines { display: flex; gap: 15px; margin-bottom: 20px; }
        .lifeline-btn { width: 60px; height: 60px; border-radius: 50%; background: rgba(255,255,255,0.05); border: 2px solid #3498db; color: #3498db; font-size: 22px; font-weight: bold; display: flex; flex-direction: column; justify-content: center; align-items: center; cursor: pointer; transition: 0.3s; }
        .lifeline-btn span { font-size: 16px; color: #f1c40f; }
        .lifeline-btn:hover { background: rgba(52, 152, 219, 0.2); transform: translateY(-3px); box-shadow: 0 5px 15px rgba(52,152,219,0.4); }
        .lifeline-btn:disabled { opacity: 0.3; pointer-events: none; border-color: #555; color: #555; }
        .lifeline-btn.flip { border-color: #9b59b6; color: #9b59b6; }
        .lifeline-btn.flip:hover { background: rgba(155, 89, 182, 0.2); }

        .quiz-area { flex: 1; display: flex; flex-direction: column; justify-content: center; }
        .question-box { background: linear-gradient(90deg, rgba(0,0,0,0.8), rgba(26, 42, 108, 0.8), rgba(0,0,0,0.8)); border: 2px solid #f1c40f; border-radius: 50px; padding: 25px; text-align: center; font-size: 28px; margin-bottom: 30px; box-shadow: 0 0 30px rgba(241, 196, 15, 0.3); transition: 0.3s; }
        
        .options { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
        .option { background: rgba(255,255,255,0.05); border: 2px solid #444; border-radius: 40px; padding: 15px 20px; font-size: 22px; cursor: pointer; display: flex; align-items: center; transition: 0.2s; }
        .option:hover { border-color: #f1c40f; background: rgba(241, 196, 15, 0.1); transform: scale(1.02); }
        .option span { color: #f1c40f; margin-right: 15px; font-weight: 700; font-size: 26px; }
        
        /* Animations for Answers */
        .option.correct { background: #2ecc71 !important; border-color: #fff; color: #000; box-shadow: 0 0 40px #2ecc71; animation: pop 0.4s; }
        .option.wrong { background: #e74c3c !important; border-color: #fff; color: #fff; box-shadow: 0 0 40px #e74c3c; animation: shake 0.5s; }
        .option.hidden { visibility: hidden; opacity: 0; }
        
        @keyframes pop { 0% { transform: scale(1); } 50% { transform: scale(1.05); } 100% { transform: scale(1); } }
        @keyframes shake { 0% { transform: translate(1px, 1px) rotate(0deg); } 10% { transform: translate(-1px, -2px) rotate(-1deg); } 20% { transform: translate(-3px, 0px) rotate(1deg); } 30% { transform: translate(3px, 2px) rotate(0deg); } 40% { transform: translate(1px, -1px) rotate(1deg); } 50% { transform: translate(-1px, 2px) rotate(-1deg); } 60% { transform: translate(-3px, 1px) rotate(0deg); } 70% { transform: translate(3px, 1px) rotate(-1deg); } 80% { transform: translate(-1px, -1px) rotate(1deg); } 90% { transform: translate(1px, 2px) rotate(0deg); } 100% { transform: translate(1px, -2px) rotate(-1deg); } }

        .money-ladder { width: 220px; background: rgba(0,0,0,0.6); border-left: 1px solid rgba(241, 196, 15, 0.3); padding: 15px; display: flex; flex-direction: column-reverse; justify-content: flex-start; overflow-y: auto; }
        .ladder-item { display: flex; justify-content: space-between; padding: 6px 10px; color: #666; font-size: 18px; border-radius: 5px; margin-bottom: 2px; transition: 0.3s;}
        .ladder-item.active { background: #f1c40f; color: #000; font-weight: bold; transform: scale(1.05); box-shadow: 0 0 15px #f1c40f; }
        .ladder-item.milestone { color: #2ecc71; }
        .ladder-item.milestone.active { background: #2ecc71; color: #000; }

        .overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.95); display: flex; flex-direction: column; justify-content: center; align-items: center; z-index: 100; text-align: center; backdrop-filter: blur(10px); }
        .overlay h1 { font-size: 60px; color: #f1c40f; margin-bottom: 10px; text-shadow: 0 0 30px #f1c40f; }
        .overlay p { font-size: 24px; color: #aaa; margin-bottom: 30px; }
        .btn { background: linear-gradient(45deg, #f1c40f, #f39c12); color: #000; border: none; padding: 15px 40px; font-size: 26px; font-weight: 700; border-radius: 30px; cursor: pointer; box-shadow: 0 5px 20px rgba(241, 196, 15, 0.4); transition: 0.3s; margin: 10px; }
        .btn:hover { transform: translateY(-3px); box-shadow: 0 8px 25px rgba(241, 196, 15, 0.6); }
        .btn:disabled { background: #444; color: #888; box-shadow: none; cursor: not-allowed; transform: none; }

        /* Countdown Overlay */
        #countdownScreen { display: none; background: #000; z-index: 300; }
        .countdown-text { font-size: 150px; color: #f1c40f; font-weight: 700; animation: scaleIn 1s infinite; text-shadow: 0 0 50px #f1c40f; }
        @keyframes scaleIn { 0% { transform: scale(0.5); opacity: 0; } 50% { transform: scale(1.2); opacity: 1; } 100% { transform: scale(1); opacity: 0; } }

        #adScreen { display: none; background: #000; z-index: 200; }
        .ad-timer { font-size: 80px; color: #fff; margin: 20px 0; }

        @media (max-width: 768px) {
            .money-ladder { display: none; }
            .options { grid-template-columns: 1fr; }
            .overlay h1 { font-size: 40px; }
        }
    </style>
</head>
<body>

    <div class="game-container">
        
        <!-- Start Menu -->
        <div class="overlay" id="startScreen">
            <h1>KBC Ultimate Pro</h1>
            <p>Experience the Real Quiz Challenge</p>
            <button class="btn" id="startBtn" onclick="showCountdown()">START GAME</button>
            <div style="margin-top: 20px; display: flex; gap: 15px;">
                <button class="btn" style="font-size: 18px; padding: 10px 20px; background: transparent; border: 1px solid #e67e22; color: #e67e22;" onclick="watchAd('coins')">Watch Ad (+200 Coins)</button>
                <button class="btn" style="font-size: 18px; padding: 10px 20px; background: transparent; border: 1px solid #3498db; color: #3498db;" onclick="watchAd('lifeline')">Watch Ad (+1 Lifeline)</button>
            </div>
            <p style="margin-top: 20px; font-size: 18px;">Coins: <span id="menuCoins" style="color:#f1c40f; font-weight:bold;">0</span></p>
        </div>

        <!-- 5 Second Countdown -->
        <div class="overlay" id="countdownScreen">
            <div class="countdown-text" id="countdownText">5</div>
        </div>

        <!-- Main Game Area -->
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

        <!-- Game Over -->
        <div class="overlay hidden" id="gameOverScreen">
            <h1 style="color: #e74c3c; text-shadow: 0 0 30px #e74c3c;">GAME OVER</h1>
            <p>You won: <span id="finalAmount" style="color:#2ecc71; font-size:40px; font-weight:bold;">₹0</span></p>
            <button class="btn" onclick="location.reload()">Play Again</button>
        </div>

        <!-- In-App Ad Screen -->
        <div class="overlay" id="adScreen">
            <h1 style="color:#fff;">Advertisement</h1>
            <div class="ad-timer" id="adTimer">15</div>
            <button class="btn" id="claimAdBtn" style="display: none;" onclick="claimReward()">Claim Reward</button>
        </div>

    </div>

    <script>
        // --- AUDIO ENGINE ---
        let audioCtx;
        function initAudio() { if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)(); }
        function playSound(type) {
            if(!audioCtx) return;
            const osc = audioCtx.createOscillator(); const gain = audioCtx.createGain();
            osc.connect(gain); gain.connect(audioCtx.destination);
            
            if(type === 'tick') { 
                osc.type = 'square'; osc.frequency.value = 800; 
                gain.gain.setValueAtTime(0.05, audioCtx.currentTime); 
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.1); 
                osc.start(); osc.stop(audioCtx.currentTime + 0.1); 
            } else if(type === 'correct') { 
                osc.type = 'sine'; osc.frequency.value = 600; 
                gain.gain.setValueAtTime(0.1, audioCtx.currentTime); 
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.5); 
                osc.start(); osc.stop(audioCtx.currentTime + 0.5); 
            } else if(type === 'wrong') { 
                osc.type = 'sawtooth'; osc.frequency.value = 150; 
                gain.gain.setValueAtTime(0.2, audioCtx.currentTime); 
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.5); 
                osc.start(); osc.stop(audioCtx.currentTime + 0.5); 
            }
        }

        // --- GAME STATE ---
        const user = "player1";
        let currentQ = 0;
        let gameQuestions = [];
        let timeLeft = 45;
        let timerInterval;
        let userData = {};
        let adAction = "";
        let adInterval;
        let canClick = true;

        const prizes = ["₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh", "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE"];

        // Fetch Player Data
        async function fetchData() {
            try {
                let res = await fetch('/api/get_data/' + user);
                userData = await res.json();
                if(document.getElementById('menuCoins')) document.getElementById('menuCoins').innerText = userData.coins;
                if(document.getElementById('count5050')) {
                    document.getElementById('count5050').innerText = userData.lifelines['5050'];
                    document.getElementById('countAudience').innerText = userData.lifelines['audience'];
                    document.getElementById('countPhone').innerText = userData.lifelines['phone'];
                    document.getElementById('countFlip').innerText = userData.lifelines['flip'];
                }
            } catch(e) { console.log("Data fetch error"); }
        }

        // Show Countdown then Start
        function showCountdown() {
            initAudio();
            document.getElementById('startScreen').classList.add('hidden');
            document.getElementById('countdownScreen').style.display = 'flex';
            
            let count = 5;
            document.getElementById('countdownText').innerText = count;
            playSound('tick');
            
            let cdInterval = setInterval(() => {
                count--;
                if (count > 0) {
                    document.getElementById('countdownText').innerText = count;
                    playSound('tick');
                } else {
                    clearInterval(cdInterval);
                    document.getElementById('countdownScreen').style.display = 'none';
                    startGame();
                }
            }, 1000);
        }

        // Start Game (Fetch Questions)
        async function startGame() {
            let btn = document.getElementById('startBtn');
            
            try {
                let res = await fetch('/api/start', {method: 'POST'});
                let data = await res.json();
                
                if(data.status === 'success' && data.questions.length > 0) {
                    gameQuestions = data.questions;
                    currentQ = 0;

                    document.getElementById('mainGameArea').classList.remove('hidden');
                    document.getElementById('moneyLadder').classList.remove('hidden');
                    
                    buildLadder();
                    loadQuestion();
                    fetchData();
                } else {
                    alert("Server busy. Please refresh.");
                }
            } catch(e) {
                alert("Connection failed. Please check internet.");
            }
        }

        // Build Money Ladder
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

        // Load Current Question
        function loadQuestion() {
            if(currentQ >= prizes.length) { winGame(); return; }
            canClick = true;
            
            document.querySelectorAll('.ladder-item').forEach(el => el.classList.remove('active'));
            let currentLadder = document.getElementById(`ladder-${currentQ}`);
            if(currentLadder) {
                currentLadder.classList.add('active');
                currentLadder.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }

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

        // Check Answer with Server
        async function checkAnswer(idx, el) {
            if (!canClick) return;
            canClick = false;
            clearInterval(timerInterval);
            
            el.style.opacity = "0.5";
            
            try {
                let res = await fetch('/api/check', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({q_idx: currentQ, selected: idx})
                });
                let data = await res.json();

                el.style.opacity = "1";
                if(data.correct) {
                    el.classList.add('correct');
                    playSound('correct');
                    setTimeout(() => { currentQ++; loadQuestion(); }, 1500);
                } else {
                    el.classList.add('wrong');
                    document.getElementById('opt-' + data.correct_idx).classList.add('correct');
                    playSound('wrong');
                    // Screen Shake
                    document.body.style.animation = "shake 0.5s";
                    setTimeout(() => { document.body.style.animation = ""; }, 500);
                    setTimeout(() => { gameOver(); }, 2000);
                }
            } catch(e) { 
                el.style.opacity = "1";
                alert("Network issue! Please click again.");
                canClick = true;
                // Restart timer manually if failed
                timerInterval = setInterval(() => {
                    timeLeft--;
                    document.getElementById('timerDisplay').innerText = timeLeft;
                    if(timeLeft <= 10) document.getElementById('timerDisplay').classList.add('warning');
                    if(timeLeft <= 0) gameOver();
                }, 1000);
            }
        }

        // Use Lifelines
        async function useLifeline(type) {
            if(userData.lifelines[type] <= 0) return alert("No lifelines left!");
            if(!canClick) return;
            
            try {
                let res = await fetch('/api/lifeline', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({type: type, q_idx: currentQ})
                });
                let data = await res.json();
                
                if(data.status === "success") {
                    fetchData(); 
                    if(type === '5050') {
                        data.wrong_indices.forEach(idx => {
                            document.getElementById('opt-' + idx).classList.add('hidden');
                        });
                    } else if(type === 'audience') {
                        alert(`Audience says: Option ${data.correct_idx + 1} is correct!`);
                    } else if(type === 'phone') {
                        alert(`Friend says: It's option ${data.correct_idx + 1}!`);
                    } else if(type === 'flip') {
                        alert("Question Flipped!");
                        let res = await fetch('/api/start', {method: 'POST'});
                        let newData = await res.json();
                        gameQuestions[currentQ] = newData.questions[0];
                        loadQuestion();
                    }
                }
            } catch(e) { alert("Lifeline error."); }
        }

        // Ads System
        function watchAd(action) {
            adAction = action;
            initAudio();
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

        // End Game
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
            if(confirm("Are you sure you want to quit?")) gameOver();
        }

        fetchData();
    </script>
</body>
</html>
"""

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
    qs = prepare_questions(9)
    active_answers = {i: q['ans'] for i, q in enumerate(qs)}
    clean_qs = [{"q": q["q"], "options": q["options"]} for q in qs]
    return jsonify({"status": "success", "questions": clean_qs})

@app.route('/api/check', methods=['POST'])
def check():
    data = request.json
    q_idx = data.get('q_idx')
    selected = data.get('selected')
    if q_idx in active_answers:
        correct_idx = active_answers[q_idx]
        return jsonify({"correct": selected == correct_idx, "correct_idx": correct_idx})
    return jsonify({"status": "error"})

@app.route('/api/lifeline', methods=['POST'])
def lifeline():
    data = request.json
    q_type = data.get('type')
    q_idx = data.get('q_idx')
    if users["player1"]["lifelines"][q_type] > 0:
        users["player1"]["lifelines"][q_type] -= 1
        correct_idx = active_answers.get(q_idx, 0)
        wrong_indices = [i for i in range(4) if i != correct_idx][:2]
        return jsonify({"status": "success", "correct_idx": correct_idx, "wrong_indices": wrong_indices})
    return jsonify({"status": "error"})

@app.route('/api/reward_coins', methods=['POST'])
def reward_coins():
    users["player1"]["coins"] += 200
    return jsonify({"status": "success"})

@app.route('/api/reward_lifeline', methods=['POST'])
def reward_lifeline():
    life = random.choice(["5050", "audience", "phone", "flip"])
    users["player1"]["lifelines"][life] += 1
    return jsonify({"status": "success"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
