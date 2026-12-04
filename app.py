from flask import Flask, request, jsonify, render_template_string
import random

app = Flask(__name__)

users = {"player1": {"coins": 500, "lifelines": {"5050": 1, "audience": 1, "phone": 1, "flip": 1}}}
active_answers = {}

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
        pool.append({"q": q_data['q'], "options": opts, "ans": opts.index(q_data['correct'])})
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
    <title>KBC Pro</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Teko:wght@400;600;700&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; user-select: none; }
        body { background: #02040a; color: white; height: 100vh; display: flex; justify-content: center; align-items: center; overflow: hidden; font-family: 'Teko', sans-serif; background: radial-gradient(circle at center, #0a1128 0%, #000000 100%); }
        
        .game-container { position: relative; width: 100%; max-width: 1000px; height: 100vh; max-height: 850px; display: flex; background: rgba(10, 15, 35, 0.85); border: 2px solid #f1c40f; border-radius: 20px; overflow: hidden; box-shadow: 0 0 60px rgba(241, 196, 15, 0.2); }
        .main-area { flex: 1; display: flex; flex-direction: column; padding: 20px; position: relative; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .quit-btn { background: rgba(231, 76, 60, 0.2); color: #e74c3c; border: 1px solid #e74c3c; padding: 8px 20px; border-radius: 20px; font-size: 20px; cursor: pointer; font-weight: 600; }
        .timer-box { width: 70px; height: 70px; display: flex; justify-content: center; align-items: center; font-size: 40px; font-weight: 700; color: #f1c40f; border: 3px solid #f1c40f; border-radius: 50%; }
        
        .lifelines { display: flex; gap: 15px; margin-bottom: 20px; }
        .lifeline-btn { width: 60px; height: 60px; border-radius: 50%; background: rgba(255,255,255,0.05); border: 2px solid #3498db; color: #3498db; font-size: 22px; font-weight: bold; display: flex; flex-direction: column; justify-content: center; align-items: center; cursor: pointer; }
        .lifeline-btn span { font-size: 16px; color: #f1c40f; }
        
        .quiz-area { flex: 1; display: flex; flex-direction: column; justify-content: center; }
        .question-box { background: rgba(0,0,0,0.8); border: 2px solid #f1c40f; border-radius: 50px; padding: 25px; text-align: center; font-size: 28px; margin-bottom: 30px; }
        .options { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
        .option { background: rgba(255,255,255,0.05); border: 2px solid #444; border-radius: 40px; padding: 15px 20px; font-size: 22px; cursor: pointer; display: flex; align-items: center; }
        .option span { color: #f1c40f; margin-right: 15px; font-weight: 700; font-size: 26px; }
        .option.correct { background: #2ecc71 !important; color: #000; }
        .option.wrong { background: #e74c3c !important; color: #fff; }
        .option.hidden { visibility: hidden; }
        
        .money-ladder { width: 220px; background: rgba(0,0,0,0.6); border-left: 1px solid rgba(241, 196, 15, 0.3); padding: 15px; display: flex; flex-direction: column-reverse; overflow-y: auto; }
        .ladder-item { display: flex; justify-content: space-between; padding: 6px 10px; color: #666; font-size: 18px; border-radius: 5px; margin-bottom: 2px; }
        .ladder-item.active { background: #f1c40f; color: #000; font-weight: bold; }
        
        .overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.95); display: flex; flex-direction: column; justify-content: center; align-items: center; z-index: 100; text-align: center; }
        .overlay h1 { font-size: 60px; color: #f1c40f; }
        .btn { background: #f1c40f; color: #000; border: none; padding: 15px 40px; font-size: 26px; font-weight: 700; border-radius: 30px; cursor: pointer; margin: 10px; }
        
        /* Loading Spinner */
        .spinner { width: 50px; height: 50px; border: 5px solid #333; border-top: 5px solid #f1c40f; border-radius: 50%; animation: spin 1s linear infinite; margin-bottom: 20px; }
        @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
        
        @media (max-width: 768px) {
            .money-ladder { display: none; }
            .options { grid-template-columns: 1fr; }
            .overlay h1 { font-size: 40px; }
        }
    </style>
</head>
<body>
    <div class="game-container">
        <!-- START SCREEN -->
        <div class="overlay" id="startScreen">
            <h1>KBC Pro</h1>
            <button class="btn" onclick="startGame()">START GAME</button>
        </div>

        <!-- LOADING SCREEN (Naya Feature) -->
        <div class="overlay" id="loadingScreen" style="display: none;">
            <div class="spinner"></div>
            <h1 style="font-size: 30px;">Server Jag Raha Hai...</h1>
            <p style="color: #aaa; margin-top: 10px;">Render free server ko start hone mein 30-50 second lagte hain. Kripya wait karein.</p>
        </div>

        <!-- MAIN GAME -->
        <div class="main-area hidden" id="mainGameArea">
            <div class="top-bar">
                <button class="quit-btn" onclick="location.reload()">Quit</button>
                <div class="timer-box" id="timerDisplay">45</div>
            </div>
            <div class="lifelines">
                <button class="lifeline-btn" onclick="useLifeline('5050')">50:50</button>
                <button class="lifeline-btn" onclick="useLifeline('audience')">👥</button>
            </div>
            <div class="quiz-area">
                <div class="question-box" id="questionText">Loading...</div>
                <div class="options" id="optionsContainer"></div>
            </div>
        </div>

        <div class="money-ladder hidden" id="moneyLadder"></div>

        <div class="overlay hidden" id="gameOverScreen">
            <h1 style="color: #e74c3c;">GAME OVER</h1>
            <p>You won: <span id="finalAmount" style="color:#2ecc71; font-size:40px;">₹0</span></p>
            <button class="btn" onclick="location.reload()">Play Again</button>
        </div>
    </div>

    <script>
        let currentQ = 0;
        let gameQuestions = [];
        let timeLeft = 45;
        let timerInterval;

        const prizes = ["₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh", "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE"];

        async function startGame() {
            // Hide start, show loading
            document.getElementById('startScreen').style.display = 'none';
            document.getElementById('loadingScreen').style.display = 'flex';
            
            try {
                let res = await fetch('/api/start', {method: 'POST'});
                let data = await res.json();
                
                if(data.status === 'success') {
                    gameQuestions = data.questions;
                    currentQ = 0;
                    
                    // Hide loading, show game
                    document.getElementById('loadingScreen').style.display = 'none';
                    document.getElementById('mainGameArea').classList.remove('hidden');
                    document.getElementById('moneyLadder').classList.remove('hidden');
                    
                    buildLadder();
                    loadQuestion();
                }
            } catch(e) {
                // Agar server so raha hai, toh error dikhao
                alert("Server so raha hai. Kripya page refresh karein aur 1 minute baad try karein.");
                location.reload();
            }
        }

        function buildLadder() {
            let ladder = document.getElementById('moneyLadder');
            ladder.innerHTML = "";
            prizes.forEach((p, i) => {
                let div = document.createElement('div');
                div.className = "ladder-item";
                div.innerHTML = `<span>${i+1}</span> <span>${p}</span>`;
                div.id = "ladder-" + i;
                ladder.appendChild(div);
            });
        }

        function loadQuestion() {
            if(currentQ >= prizes.length) { gameOver(); return; }
            
            document.querySelectorAll('.ladder-item').forEach(el => el.classList.remove('active'));
            let currentLadder = document.getElementById(`ladder-${currentQ}`);
            if(currentLadder) currentLadder.classList.add('active');

            let q = gameQuestions[currentQ];
            document.getElementById('questionText').innerText = q.q;
            
            let optCont = document.getElementById('optionsContainer');
            optCont.innerHTML = "";
            
            q.options.forEach((opt, i) => {
                let div = document.createElement('div');
                div.className = "option";
                div.id = "opt-" + i;
                div.innerHTML = `<span>${String.fromCharCode(65+i)}</span> ${opt}`;
                div.onclick = () => checkAnswer(i, div);
                optCont.appendChild(div);
            });

            timeLeft = 45;
            document.getElementById('timerDisplay').innerText = timeLeft;
            
            clearInterval(timerInterval);
            timerInterval = setInterval(() => {
                timeLeft--;
                document.getElementById('timerDisplay').innerText = timeLeft;
                if(timeLeft <= 0) { clearInterval(timerInterval); gameOver(); }
            }, 1000);
        }

        async function checkAnswer(idx, el) {
            clearInterval(timerInterval);
            
            try {
                let res = await fetch('/api/check', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({q_idx: currentQ, selected: idx})
                });
                let data = await res.json();

                if(data.correct) {
                    el.classList.add('correct');
                    setTimeout(() => { currentQ++; loadQuestion(); }, 1500);
                } else {
                    el.classList.add('wrong');
                    document.getElementById('opt-' + data.correct_idx).classList.add('correct');
                    setTimeout(() => { gameOver(); }, 2000);
                }
            } catch(e) { gameOver(); }
        }

        async function useLifeline(type) {
            try {
                let res = await fetch('/api/lifeline', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({type: type, q_idx: currentQ})
                });
                let data = await res.json();
                
                if(data.status === "success") {
                    if(type === '5050') {
                        data.wrong_indices.forEach(idx => {
                            document.getElementById('opt-' + idx).classList.add('hidden');
                        });
                    } else if(type === 'audience') {
                        alert(`Audience says: Option ${String.fromCharCode(65 + data.correct_idx)} is correct!`);
                    }
                }
            } catch(e) { alert("Error"); }
        }

        function gameOver() {
            clearInterval(timerInterval);
            document.getElementById('mainGameArea').classList.add('hidden');
            document.getElementById('moneyLadder').classList.add('hidden');
            document.getElementById('gameOverScreen').classList.remove('hidden');
            let won = currentQ === 0 ? "₹ 0" : prizes[currentQ - 1];
            document.getElementById('finalAmount').innerText = won;
        }
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(HTML_CODE)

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

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
