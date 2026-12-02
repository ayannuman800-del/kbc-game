from __future__ import annotations

import json
import os
import random
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template_string, request, session


# -----------------------------------------------------------------------------
# APP CONFIGURATION
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("KBC_DB_PATH", str(BASE_DIR / "kbc_game.db")))

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("KBC_SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=32 * 1024,
)

DEFAULT_USERNAME = "player1"
STARTING_COINS = 500
STARTING_LIFELINES = {"5050": 1, "audience": 1, "phone": 1, "flip": 1}
PRIZES = [
    "₹ 1,000", "₹ 5,000", "₹ 10,000", "₹ 50,000", "₹ 1 Lakh",
    "₹ 5 Lakh", "₹ 10 Lakh", "₹ 50 Lakh", "₹ 1 CRORE",
]


# -----------------------------------------------------------------------------
# DATABASE: user balances and each browser's active game are stored separately.
# This fixes the old global active_answers dictionary, which mixed players' games.
# -----------------------------------------------------------------------------
def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                coins INTEGER NOT NULL DEFAULT 500,
                tickets INTEGER NOT NULL DEFAULT 1,
                lifelines TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS games (
                game_id TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                questions TEXT NOT NULL,
                current_q INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        conn.execute(
            "INSERT OR IGNORE INTO users (username, coins, tickets, lifelines) VALUES (?, ?, ?, ?)",
            (DEFAULT_USERNAME, STARTING_COINS, 1, json.dumps(STARTING_LIFELINES)),
        )
        conn.commit()


def ensure_user(conn: sqlite3.Connection, username: str) -> sqlite3.Row:
    conn.execute(
        "INSERT OR IGNORE INTO users (username, coins, tickets, lifelines) VALUES (?, ?, ?, ?)",
        (username, STARTING_COINS, 1, json.dumps(STARTING_LIFELINES)),
    )
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    assert row is not None
    return row


def current_username() -> str:
    # This simple single-player build uses one default profile per browser session.
    # A real multi-account release should add proper login and account ownership.
    return str(session.setdefault("username", DEFAULT_USERNAME))


def current_game(conn: sqlite3.Connection) -> sqlite3.Row | None:
    game_id = session.get("game_id")
    if not game_id:
        return None
    return conn.execute(
        "SELECT * FROM games WHERE game_id = ? AND username = ?",
        (game_id, current_username()),
    ).fetchone()


def user_payload(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "coins": int(row["coins"]),
        "tickets": int(row["tickets"]),
        "lifelines": json.loads(row["lifelines"]),
    }


# -----------------------------------------------------------------------------
# QUESTION BANK
# -----------------------------------------------------------------------------
REAL_QUESTIONS = [
    {"q": "Bharat ki rajdhani kya hai?", "correct": "New Delhi", "wrong": ["Mumbai", "Kolkata", "Chennai"]},
    {"q": "Sabse bada mahasagar kaunsa hai?", "correct": "Pacific Ocean", "wrong": ["Atlantic Ocean", "Indian Ocean", "Arctic Ocean"]},
    {"q": "Pani ka rasayanik sutra kya hai?", "correct": "H2O", "wrong": ["CO2", "O2", "NaCl"]},
    {"q": "HTML ka full form kya hai?", "correct": "Hyper Text Markup Language", "wrong": ["High Text Language", "Hyper Tabular", "Home Tool"]},
    {"q": "Bharat ko azaadi kab mili?", "correct": "1947", "wrong": ["1945", "1950", "1942"]},
    {"q": "Duniya ka sabse uncha parvat kaunsa hai?", "correct": "Mount Everest", "wrong": ["K2", "Kanchenjunga", "Makalu"]},
    {"q": "Sabse tez daudne wala jaanwar kaunsa hai?", "correct": "Cheetah", "wrong": ["Sher", "Ghoda", "Kutta"]},
    {"q": "Maanav sharir mein aam taur par kitni haddiyan hoti hain?", "correct": "206", "wrong": ["200", "210", "250"]},
    {"q": "Surya se sabse nazdeek grah kaunsa hai?", "correct": "Mercury", "wrong": ["Earth", "Venus", "Mars"]},
    {"q": "Taj Mahal kis sheher mein hai?", "correct": "Agra", "wrong": ["Delhi", "Jaipur", "Lucknow"]},
    {"q": "1 KB ko paramparik computing hisaab se kitne bytes maana jata hai?", "correct": "1024", "wrong": ["1000", "512", "2048"]},
    {"q": "Bijli ke experiments ke liye kaun mashhoor hain?", "correct": "Benjamin Franklin", "wrong": ["Newton", "Nikola Tesla", "Einstein"]},
    {"q": "Duniya ka sabse bada planet kaunsa hai?", "correct": "Jupiter", "wrong": ["Earth", "Saturn", "Neptune"]},
    {"q": "Sookhi hawa mein oxygen lagbhag kitne pratishat hoti hai?", "correct": "21%", "wrong": ["50%", "10%", "78%"]},
    {"q": "Vacuum mein light ki speed lagbhag kitni hai?", "correct": "3 Lakh km/s", "wrong": ["1 Lakh km/s", "5 Lakh km/s", "10 Lakh km/s"]},
    {"q": "Bharat ka rashtriya pakshi kaunsa hai?", "correct": "Mor", "wrong": ["Kauwa", "Tota", "Kabootar"]},
    {"q": "Windows 11 kis company ka operating system hai?", "correct": "Microsoft", "wrong": ["Apple", "Google", "Linux"]},
    {"q": "RAM ka full form kya hai?", "correct": "Random Access Memory", "wrong": ["Read Access Memory", "Real Action Memory", "Rapid Access Memory"]},
    {"q": "Mahabharat ki rachna parampara se kiske naam se judi hai?", "correct": "Ved Vyas", "wrong": ["Valmiki", "Tulsidas", "Kalidas"]},
    {"q": "Australia ki rajdhani kya hai?", "correct": "Canberra", "wrong": ["Sydney", "Melbourne", "Perth"]},
]


def prepare_questions(num: int = 9) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []

    for item in REAL_QUESTIONS:
        options = [item["correct"], *item["wrong"]]
        random.shuffle(options)
        pool.append({"q": item["q"], "options": options, "ans": options.index(item["correct"])})

    # Generate arithmetic questions with four guaranteed-distinct choices.
    for _ in range(15):
        a, b = random.randint(10, 99), random.randint(10, 99)
        answer = a + b
        choices = {answer}
        while len(choices) < 4:
            choices.add(answer + random.choice([-25, -17, -9, 7, 13, 21, 30]))
        options = [str(value) for value in choices]
        random.shuffle(options)
        pool.append({"q": f"Calculate: {a} + {b} = ?", "options": options, "ans": options.index(str(answer))})

    return random.sample(pool, min(num, len(pool)))


def public_question(question: dict[str, Any]) -> dict[str, Any]:
    # Never send the correct answer index to the browser.
    return {"q": question["q"], "options": question["options"]}


# -----------------------------------------------------------------------------
# FRONTEND
# Key fix: .hidden now really hides elements. In the old file it was missing,
# so the start overlay stayed over the game and blocked clicks.
# -----------------------------------------------------------------------------
HTML_CODE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="theme-color" content="#050816">
<title>KBC Pro Max</title>
<style>
:root{--gold:#f4c542;--blue:#162b69;--panel:rgba(8,14,34,.94);--muted:#aab2c8;--green:#28c76f;--red:#ff5757}
*{box-sizing:border-box;margin:0;padding:0}
[hidden],.hidden{display:none!important}
body{min-height:100vh;background:radial-gradient(circle at 50% 35%,#14234c 0%,#070b19 48%,#02040a 100%);color:#fff;font-family:Arial,Helvetica,sans-serif;display:flex;justify-content:center;align-items:center;padding:12px}
button{font:inherit}
.game-container{position:relative;width:min(1120px,100%);min-height:min(760px,calc(100vh - 24px));display:flex;background:var(--panel);border:1px solid rgba(244,197,66,.7);border-radius:22px;overflow:hidden;box-shadow:0 18px 70px rgba(0,0,0,.45)}
.main-area{min-width:0;flex:1;display:flex;flex-direction:column;padding:clamp(14px,3vw,28px);position:relative}
.top-bar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:22px}
.brand{font-size:clamp(18px,3vw,25px);font-weight:800;letter-spacing:1px;color:var(--gold)}
.quit-btn{background:rgba(255,87,87,.12);color:#ff7777;border:1px solid #ff5757;padding:10px 18px;border-radius:22px;cursor:pointer;min-height:42px}
.timer-box{flex:0 0 66px;width:66px;height:66px;display:grid;place-items:center;font-size:30px;font-weight:800;color:var(--gold);border:3px solid var(--gold);border-radius:50%;box-shadow:0 0 18px rgba(244,197,66,.2)}
.timer-box.warning{color:var(--red);border-color:var(--red);animation:pulse .55s infinite alternate}
@keyframes pulse{to{transform:scale(1.06)}}
.lifelines{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:20px}
.lifeline-btn{min-width:62px;min-height:58px;padding:7px 10px;border-radius:15px;background:#101d3a;border:1px solid #438bd8;color:#78baff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;cursor:pointer;font-weight:700}
.lifeline-btn span{font-size:13px;color:var(--gold)}
.lifeline-btn.flip{border-color:#b77be8;color:#d4a4ff}
.lifeline-btn:disabled{opacity:.35;cursor:not-allowed}
.quiz-area{flex:1;display:flex;flex-direction:column;justify-content:center;min-height:260px}
.question-box{background:linear-gradient(105deg,rgba(0,0,0,.65),rgba(25,48,112,.85),rgba(0,0,0,.65));border:1px solid var(--gold);border-radius:22px;padding:clamp(18px,4vw,30px);text-align:center;font-size:clamp(19px,3vw,28px);line-height:1.35;margin-bottom:22px;min-height:100px;display:grid;place-items:center;overflow-wrap:anywhere}
.options{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.option{min-width:0;background:rgba(255,255,255,.055);border:1px solid #59627a;border-radius:16px;padding:15px 17px;font-size:clamp(15px,2.2vw,19px);line-height:1.35;display:flex;align-items:center;text-align:left;gap:12px;cursor:pointer;overflow-wrap:anywhere;min-height:62px;color:#fff}
.option:disabled{cursor:default}
.option:hover:not(:disabled){border-color:var(--gold);background:rgba(244,197,66,.1)}
.option .letter{flex:0 0 30px;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:rgba(244,197,66,.14);color:var(--gold);font-weight:800}
.option.correct{background:rgba(40,199,111,.85)!important;border-color:#fff;color:#04170c}
.option.wrong{background:rgba(255,87,87,.9)!important;border-color:#fff;color:#fff}
.option.hidden{display:none!important}
.hint-box{margin-top:14px;padding:12px 14px;background:rgba(53,125,220,.14);border:1px solid rgba(95,163,255,.55);border-radius:12px;color:#dceaff;line-height:1.45}
.money-ladder{width:230px;flex:0 0 230px;background:rgba(0,0,0,.35);border-left:1px solid rgba(244,197,66,.25);padding:18px 13px;display:flex;flex-direction:column;justify-content:center;gap:5px}
.ladder-title{text-align:center;color:var(--gold);font-weight:800;margin-bottom:10px;letter-spacing:1px}
.ladder-item{display:flex;justify-content:space-between;gap:8px;padding:9px 10px;color:#8c94a8;font-size:14px;border-radius:8px}
.ladder-item.active{background:var(--gold);color:#111827;font-weight:800}
.ladder-item.milestone{color:#62d99a}
.ladder-item.milestone.active{background:var(--green);color:#03150a}
.overlay{position:absolute;inset:0;background:rgba(1,3,11,.96);display:flex;flex-direction:column;justify-content:center;align-items:center;z-index:20;text-align:center;padding:24px;overflow:auto}
.overlay h1{font-size:clamp(36px,8vw,62px);color:var(--gold);margin-bottom:12px;text-shadow:0 0 24px rgba(244,197,66,.35)}
.overlay p{font-size:clamp(15px,3vw,19px);color:var(--muted);margin:7px 0 20px;line-height:1.5;max-width:560px}
.btn{background:linear-gradient(45deg,#f4c542,#f39c12);color:#111;border:0;padding:14px 30px;font-size:18px;font-weight:800;border-radius:28px;cursor:pointer;min-height:48px;margin:7px}
.btn:disabled{opacity:.5;cursor:not-allowed}
.menu-actions{display:flex;flex-wrap:wrap;justify-content:center;gap:8px}
.small-note{font-size:13px!important;color:#8d98b2!important;margin-top:18px!important}
@media(max-width:760px){body{padding:0;align-items:stretch}.game-container{min-height:100vh;border-radius:0;border-left:0;border-right:0}.money-ladder{display:none}.main-area{padding:16px}.top-bar{margin-bottom:16px}.options{grid-template-columns:1fr}.option{min-height:54px}.question-box{margin-bottom:16px}.lifelines{gap:7px}.lifeline-btn{flex:1;min-width:58px}}
@media(min-width:761px) and (max-height:650px){.game-container{min-height:600px}.question-box{padding:15px;margin-bottom:14px}.main-area{padding:15px}.lifelines{margin-bottom:12px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
</style>
</head>
<body>
<div class="game-container">
  <section class="overlay" id="startScreen">
    <h1>KBC PRO MAX</h1>
    <p>Ultimate Quiz Challenge<br>Apne knowledge ko test karo!</p>
    <button class="btn" id="startBtn" type="button">START GAME</button>
    <div class="menu-actions">
      <button class="btn" id="coinsBtn" type="button" disabled title="Ad rewards are not configured">Ad Rewards Coming Soon</button>
    </div>
    <p>Coins: <strong id="menuCoins" style="color:var(--gold)">500</strong></p>
    <p class="small-note">Yeh virtual quiz game hai. Prize amounts game score hain, cash payout nahi.</p>
  </section>

  <main class="main-area hidden" id="mainGameArea">
    <div class="top-bar">
      <div class="brand">KBC PRO MAX</div>
      <button class="quit-btn" id="quitBtn" type="button">Quit</button>
      <div class="timer-box" id="timerDisplay" aria-live="off">45</div>
    </div>
    <div class="lifelines" aria-label="Lifelines">
      <button class="lifeline-btn" id="ll5050" type="button">50:50 <span id="count5050">1</span></button>
      <button class="lifeline-btn" id="llAudience" type="button">Audience <span id="countAudience">1</span></button>
      <button class="lifeline-btn" id="llPhone" type="button">Phone <span id="countPhone">1</span></button>
      <button class="lifeline-btn flip" id="llFlip" type="button">Flip <span id="countFlip">1</span></button>
    </div>
    <div class="quiz-area">
      <div class="question-box" id="questionText" aria-live="polite">Question loading...</div>
      <div class="options" id="optionsContainer"></div>
      <div class="hint-box hidden" id="hintBox" aria-live="polite"></div>
    </div>
  </main>

  <aside class="money-ladder hidden" id="moneyLadder">
    <div class="ladder-title">PRIZE LADDER</div>
  </aside>

  <section class="overlay hidden" id="gameOverScreen">
    <h1 id="endTitle">GAME OVER</h1>
    <p>You won: <strong id="finalAmount" style="color:var(--green);font-size:32px">₹ 0</strong></p>
    <button class="btn" id="playAgainBtn" type="button">Play Again</button>
  </section>
</div>
<script>
'use strict';
const prizes = ["₹ 1,000","₹ 5,000","₹ 10,000","₹ 50,000","₹ 1 Lakh","₹ 5 Lakh","₹ 10 Lakh","₹ 50 Lakh","₹ 1 CRORE"];
const letters = ['A','B','C','D'];
let currentQ = 0;
let gameQuestions = [];
let timeLeft = 45;
let timerInterval = null;
let advanceTimeout = null;
let canClick = false;
let userData = {coins:500, lifelines:{'5050':1,audience:1,phone:1,flip:1}};
let audioCtx = null;

const el = id => document.getElementById(id);

async function api(url, options = {}) {
  const response = await fetch(url, {
    credentials: 'same-origin',
    headers: {'Content-Type':'application/json', ...(options.headers || {})},
    ...options
  });
  let data;
  try { data = await response.json(); }
  catch { throw new Error('Server ne valid response nahi bheja.'); }
  if (!response.ok) throw new Error(data.message || `Server error (${response.status})`);
  return data;
}

function initAudio() {
  try {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (AudioContextClass && !audioCtx) audioCtx = new AudioContextClass();
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
  } catch (error) { console.warn('Audio unavailable:', error); }
}
function playSound(type) {
  if (!audioCtx) return;
  try {
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain); gain.connect(audioCtx.destination);
    const now = audioCtx.currentTime;
    if (type === 'tick') {
      osc.type='square'; osc.frequency.value=760;
      gain.gain.setValueAtTime(.035,now); gain.gain.exponentialRampToValueAtTime(.001,now+.09);
      osc.start(now); osc.stop(now+.09);
    } else if (type === 'correct') {
      osc.type='sine'; osc.frequency.setValueAtTime(520,now); osc.frequency.setValueAtTime(760,now+.13);
      gain.gain.setValueAtTime(.09,now); gain.gain.exponentialRampToValueAtTime(.001,now+.35);
      osc.start(now); osc.stop(now+.35);
    } else {
      osc.type='sawtooth'; osc.frequency.value=145;
      gain.gain.setValueAtTime(.08,now); gain.gain.exponentialRampToValueAtTime(.001,now+.35);
      osc.start(now); osc.stop(now+.35);
    }
  } catch (error) { console.warn('Sound error:', error); }
}

function updateUserUI() {
  el('menuCoins').textContent = userData.coins ?? 0;
  for (const type of ['5050','audience','phone','flip']) {
    const count = Number(userData.lifelines?.[type] || 0);
    const countEl = el(type === '5050' ? 'count5050' : type === 'audience' ? 'countAudience' : type === 'phone' ? 'countPhone' : 'countFlip');
    countEl.textContent = count;
    const buttonId = type === '5050' ? 'll5050' : type === 'audience' ? 'llAudience' : type === 'phone' ? 'llPhone' : 'llFlip';
    el(buttonId).disabled = count <= 0 || !canClick;
  }
}

async function fetchData() {
  try {
    userData = await api('/api/get_data');
    updateUserUI();
  } catch (error) {
    console.error('Profile load failed:', error);
    showHint('Profile load nahi hua: ' + error.message);
  }
}

function showHint(message) {
  const box = el('hintBox');
  box.textContent = message;
  box.classList.remove('hidden');
}
function clearHint() {
  el('hintBox').textContent = '';
  el('hintBox').classList.add('hidden');
}
function stopTimer() {
  if (timerInterval !== null) clearInterval(timerInterval);
  timerInterval = null;
}
function stopPendingActions() {
  stopTimer();
  if (advanceTimeout !== null) clearTimeout(advanceTimeout);
  advanceTimeout = null;
}
function startTimer() {
  stopTimer();
  timeLeft = 45;
  el('timerDisplay').textContent = timeLeft;
  el('timerDisplay').classList.remove('warning');
  timerInterval = setInterval(() => {
    timeLeft -= 1;
    el('timerDisplay').textContent = timeLeft;
    if (timeLeft <= 10) {
      el('timerDisplay').classList.add('warning');
      playSound('tick');
    }
    if (timeLeft <= 0) {
      stopTimer();
      canClick = false;
      updateUserUI();
      gameOver();
    }
  }, 1000);
}

function buildLadder() {
  const ladder = el('moneyLadder');
  ladder.innerHTML = '<div class="ladder-title">PRIZE LADDER</div>';
  prizes.forEach((prize, index) => {
    const row = document.createElement('div');
    row.className = 'ladder-item' + (index === prizes.length - 1 ? ' milestone' : '');
    row.id = 'ladder-' + index;
    const number = document.createElement('span'); number.textContent = String(index + 1);
    const amount = document.createElement('span'); amount.textContent = prize;
    row.append(number, amount);
    ladder.appendChild(row);
  });
}

async function startGame() {
  const button = el('startBtn');
  button.disabled = true;
  button.textContent = 'Loading...';
  initAudio();
  try {
    const data = await api('/api/start', {method:'POST', body:JSON.stringify({})});
    if (data.status !== 'success' || !Array.isArray(data.questions) || data.questions.length !== prizes.length) {
      throw new Error(data.message || 'Questions load nahi hue.');
    }
    gameQuestions = data.questions;
    currentQ = 0;
    el('startScreen').classList.add('hidden');
    el('gameOverScreen').classList.add('hidden');
    el('mainGameArea').classList.remove('hidden');
    el('moneyLadder').classList.remove('hidden');
    buildLadder();
    await fetchData();
    loadQuestion();
  } catch (error) {
    alert('Game start nahi hua: ' + error.message + '\nCheck karein ki Python server chal raha hai.');
  } finally {
    button.disabled = false;
    button.textContent = 'START GAME';
  }
}

function loadQuestion() {
  stopPendingActions();
  clearHint();
  if (currentQ >= gameQuestions.length) { winGame(); return; }
  const question = gameQuestions[currentQ];
  if (!question || !Array.isArray(question.options) || question.options.length !== 4) {
    showHint('Question data galat hai. Game ko restart karein.');
    canClick = false;
    return;
  }
  document.querySelectorAll('.ladder-item').forEach(row => row.classList.remove('active'));
  const activeRow = el('ladder-' + currentQ);
  if (activeRow) activeRow.classList.add('active');
  el('questionText').textContent = question.q;
  const container = el('optionsContainer');
  container.innerHTML = '';
  question.options.forEach((option, index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'option';
    button.id = 'opt-' + index;
    const letter = document.createElement('span');
    letter.className = 'letter';
    letter.textContent = letters[index];
    const text = document.createElement('span');
    text.textContent = option;
    button.append(letter, text);
    button.addEventListener('click', () => checkAnswer(index, button));
    container.appendChild(button);
  });
  canClick = true;
  updateUserUI();
  startTimer();
}

async function checkAnswer(index, selectedButton) {
  if (!canClick) return;
  canClick = false;
  stopTimer();
  document.querySelectorAll('.option').forEach(button => button.disabled = true);
  updateUserUI();
  try {
    const data = await api('/api/check', {
      method:'POST',
      body:JSON.stringify({q_idx:currentQ, selected:index})
    });
    if (data.correct) {
      selectedButton.classList.add('correct');
      playSound('correct');
      if (data.completed) {
        advanceTimeout = setTimeout(winGame, 1100);
      } else {
        advanceTimeout = setTimeout(() => { currentQ += 1; loadQuestion(); }, 1100);
      }
    } else {
      selectedButton.classList.add('wrong');
      const rightButton = el('opt-' + data.correct_idx);
      if (rightButton) rightButton.classList.add('correct');
      playSound('wrong');
      advanceTimeout = setTimeout(gameOver, 1500);
    }
  } catch (error) {
    selectedButton.classList.remove('wrong','correct');
    document.querySelectorAll('.option').forEach(button => button.disabled = false);
    canClick = true;
    showHint('Answer submit nahi hua: ' + error.message + ' — dobara try karein.');
    startTimer();
    updateUserUI();
  }
}

async function useLifeline(type) {
  if (!canClick) return;
  const buttonId = type === '5050' ? 'll5050' : type === 'audience' ? 'llAudience' : type === 'phone' ? 'llPhone' : 'llFlip';
  const button = el(buttonId);
  if (button.disabled) return;
  button.disabled = true;
  try {
    const data = await api('/api/lifeline', {
      method:'POST',
      body:JSON.stringify({type, q_idx:currentQ})
    });
    if (data.status !== 'success') throw new Error(data.message || 'Lifeline use nahi hui.');
    userData = data.user;
    updateUserUI();
    if (type === '5050') {
      data.wrong_indices.forEach(index => {
        const option = el('opt-' + index);
        if (option) option.classList.add('hidden');
      });
      showHint('50:50 use hua: do galat options hata diye gaye.');
    } else if (type === 'audience') {
      const result = data.percentages.map((value, index) => `${letters[index]}: ${value}%`).join('   |   ');
      showHint('Audience poll: ' + result);
    } else if (type === 'phone') {
      showHint(`Friend ka suggestion: Option ${letters[data.suggested_idx]} (${data.confidence}% confidence). Yeh sirf hint hai.`);
    } else if (type === 'flip') {
      gameQuestions[currentQ] = data.question;
      showHint('Question badal diya gaya hai. Naya question solve karein.');
      loadQuestion();
      showHint('Question badal diya gaya hai. Naya question solve karein.');
    }
  } catch (error) {
    showHint(error.message);
    updateUserUI();
  }
}

function showEndScreen(won) {
  stopPendingActions();
  canClick = false;
  el('mainGameArea').classList.add('hidden');
  el('moneyLadder').classList.add('hidden');
  el('endTitle').textContent = won ? 'YOU WON!' : 'GAME OVER';
  el('endTitle').style.color = won ? 'var(--green)' : 'var(--red)';
  const amount = won ? prizes[prizes.length - 1] : (currentQ === 0 ? '₹ 0' : prizes[Math.min(currentQ - 1, prizes.length - 1)]);
  el('finalAmount').textContent = amount;
  el('gameOverScreen').classList.remove('hidden');
  updateUserUI();
}
function gameOver() { showEndScreen(false); }
function winGame() { currentQ = prizes.length; showEndScreen(true); }
function quitGame() {
  if (confirm('Kya aap game quit karna chahte hain?')) gameOver();
}
function restartToMenu() {
  stopPendingActions();
  canClick = false;
  gameQuestions = [];
  currentQ = 0;
  el('gameOverScreen').classList.add('hidden');
  el('mainGameArea').classList.add('hidden');
  el('moneyLadder').classList.add('hidden');
  el('startScreen').classList.remove('hidden');
  fetchData();
}

el('startBtn').addEventListener('click', startGame);
el('quitBtn').addEventListener('click', quitGame);
el('playAgainBtn').addEventListener('click', restartToMenu);
el('ll5050').addEventListener('click', () => useLifeline('5050'));
el('llAudience').addEventListener('click', () => useLifeline('audience'));
el('llPhone').addEventListener('click', () => useLifeline('phone'));
el('llFlip').addEventListener('click', () => useLifeline('flip'));
fetchData();
</script>
</body>
</html>'''


# -----------------------------------------------------------------------------
# API ROUTES
# -----------------------------------------------------------------------------
@app.get("/")
def home():
    return render_template_string(HTML_CODE)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "message": "KBC Pro Max server is running"})


@app.get("/api/get_data")
def get_data():
    username = current_username()
    with closing(connect_db()) as conn:
        row = ensure_user(conn, username)
        conn.commit()
        return jsonify(user_payload(row))


@app.post("/api/start")
def start_game():
    username = current_username()
    questions = prepare_questions(len(PRIZES))
    game_id = secrets.token_urlsafe(24)
    with closing(connect_db()) as conn:
        ensure_user(conn, username)
        conn.execute(
            "INSERT INTO games (game_id, username, questions, current_q, status) VALUES (?, ?, ?, 0, 'active')",
            (game_id, username, json.dumps(questions, ensure_ascii=False)),
        )
        conn.commit()
    session["game_id"] = game_id
    return jsonify({
        "status": "success",
        "current_q": 0,
        "questions": [public_question(question) for question in questions],
    })


@app.post("/api/check")
def check_answer():
    data = request.get_json(silent=True) or {}
    try:
        selected = int(data.get("selected"))
        requested_q = int(data.get("q_idx"))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Invalid answer data."}), 400
    if selected not in range(4):
        return jsonify({"status": "error", "message": "Option number is invalid."}), 400

    with closing(connect_db()) as conn:
        game = current_game(conn)
        if game is None or game["status"] != "active":
            return jsonify({"status": "error", "message": "Active game nahi mila. Naya game start karein."}), 409
        current_q = int(game["current_q"])
        questions = json.loads(game["questions"])
        if requested_q != current_q or current_q >= len(questions):
            return jsonify({"status": "error", "message": "Question state match nahi hui. Game restart karein."}), 409

        correct_idx = int(questions[current_q]["ans"])
        is_correct = selected == correct_idx
        completed = False
        if is_correct:
            next_q = current_q + 1
            completed = next_q >= len(questions)
            conn.execute(
                "UPDATE games SET current_q = ?, status = ? WHERE game_id = ?",
                (next_q, "won" if completed else "active", game["game_id"]),
            )
        else:
            conn.execute("UPDATE games SET status = 'lost' WHERE game_id = ?", (game["game_id"],))
        conn.commit()
        return jsonify({
            "correct": is_correct,
            "correct_idx": correct_idx,
            "completed": completed,
        })


@app.post("/api/lifeline")
def use_lifeline():
    data = request.get_json(silent=True) or {}
    lifeline_type = str(data.get("type", ""))
    try:
        requested_q = int(data.get("q_idx"))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Invalid question number."}), 400
    if lifeline_type not in STARTING_LIFELINES:
        return jsonify({"status": "error", "message": "Unknown lifeline."}), 400

    username = current_username()
    with closing(connect_db()) as conn:
        game = current_game(conn)
        if game is None or game["status"] != "active":
            return jsonify({"status": "error", "message": "Active game nahi mila."}), 409
        current_q = int(game["current_q"])
        questions = json.loads(game["questions"])
        if requested_q != current_q or current_q >= len(questions):
            return jsonify({"status": "error", "message": "Question state match nahi hui."}), 409

        user = ensure_user(conn, username)
        counts = json.loads(user["lifelines"])
        if int(counts.get(lifeline_type, 0)) <= 0:
            return jsonify({"status": "error", "message": "Is lifeline ke uses khatam ho gaye."}), 409

        correct_idx = int(questions[current_q]["ans"])
        result: dict[str, Any] = {"status": "success"}
        if lifeline_type == "5050":
            wrong_indices = [i for i in range(4) if i != correct_idx]
            result["wrong_indices"] = random.sample(wrong_indices, 2)
        elif lifeline_type == "audience":
            correct_percent = random.randint(52, 76)
            remaining = 100 - correct_percent
            cuts = sorted([0, random.randint(0, remaining), random.randint(0, remaining), remaining])
            wrong_values = [cuts[i + 1] - cuts[i] for i in range(3)]
            random.shuffle(wrong_values)
            percentages = [0, 0, 0, 0]
            percentages[correct_idx] = correct_percent
            wrong_positions = [i for i in range(4) if i != correct_idx]
            for position, value in zip(wrong_positions, wrong_values):
                percentages[position] = value
            result["percentages"] = percentages
        elif lifeline_type == "phone":
            if random.random() < 0.78:
                suggested_idx = correct_idx
                confidence = random.randint(75, 92)
            else:
                suggested_idx = random.choice([i for i in range(4) if i != correct_idx])
                confidence = random.randint(45, 68)
            result.update({"suggested_idx": suggested_idx, "confidence": confidence})
        elif lifeline_type == "flip":
            replacement = prepare_questions(1)[0]
            questions[current_q] = replacement
            conn.execute(
                "UPDATE games SET questions = ? WHERE game_id = ?",
                (json.dumps(questions, ensure_ascii=False), game["game_id"]),
            )
            result["question"] = public_question(replacement)

        counts[lifeline_type] -= 1
        conn.execute(
            "UPDATE users SET lifelines = ? WHERE username = ?",
            (json.dumps(counts), username),
        )
        conn.commit()
        updated_user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        assert updated_user is not None
        result["user"] = user_payload(updated_user)
        return jsonify(result)


@app.post("/api/reward")
def ad_reward_not_configured():
    # Do not grant rewards just because a client-side timer elapsed.
    # Real ad rewards require a verified ad-provider callback on the server.
    return jsonify({
        "status": "unavailable",
        "message": "Ad rewards abhi configure nahi hain. Verified ad integration zaroori hai.",
    }), 501


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"status": "error", "message": "API endpoint nahi mila."}), 404
    return "Page not found", 404


@app.errorhandler(500)
def internal_error(_error):
    app.logger.exception("Unexpected server error")
    if request.path.startswith("/api/"):
        return jsonify({"status": "error", "message": "Server mein internal error aaya."}), 500
    return "Server error. Terminal mein error check karein.", 500


initialize_db()

if __name__ == "__main__":
    # 0.0.0.0 lets another device on the same Wi-Fi open the game using this PC's
    # local IP. Do not expose Flask's built-in server directly to the public internet.
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
