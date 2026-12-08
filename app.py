from flask import Flask, request, jsonify, render_template_string
import random

app = Flask(__name__)

# --- IN-MEMORY DATABASE ---
# Har user ke paas ek username aur password hoga, phone number nahi.
users = {} 
messages = [] # Sabhi messages yahan save honge

HTML_CODE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Anonymous Chat App</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap');
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Inter', sans-serif; }
        body { background: #0f172a; color: white; height: 100vh; display: flex; justify-content: center; align-items: center; }
        
        .container { background: #1e293b; width: 100%; max-width: 400px; padding: 25px; border-radius: 15px; border: 2px solid #3b82f6; box-shadow: 0 0 20px rgba(59, 130, 246, 0.3); }
        
        h2 { text-align: center; color: #3b82f6; margin-bottom: 20px; }
        
        input { width: 100%; padding: 12px; margin-bottom: 15px; background: #0f172a; border: 1px solid #334155; color: white; border-radius: 8px; outline: none; }
        input:focus { border-color: #3b82f6; }
        
        .btn { width: 100%; padding: 12px; background: #3b82f6; color: white; border: none; border-radius: 8px; font-weight: 600; cursor: pointer; margin-bottom: 10px; }
        .btn:hover { background: #2563eb; }
        .btn-green { background: #10b981; }
        .btn-green:hover { background: #059669; }
        
        .hidden { display: none !important; }
        
        /* Chat Screen */
        .chat-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; border-bottom: 1px solid #334155; padding-bottom: 10px; }
        .logout { color: #ef4444; cursor: pointer; font-size: 14px; }
        
        .inbox { height: 300px; overflow-y: auto; background: #0f172a; border-radius: 8px; padding: 10px; margin-bottom: 15px; display: flex; flex-direction: column; gap: 10px; }
        .msg { background: #1e293b; padding: 10px; border-radius: 8px; font-size: 14px; border-left: 3px solid #3b82f6; }
        .msg .sender { font-size: 11px; color: #94a3b8; margin-bottom: 5px; }
        
        textarea { width: 100%; padding: 12px; background: #0f172a; border: 1px solid #334155; color: white; border-radius: 8px; resize: none; outline: none; margin-bottom: 10px; }
        textarea:focus { border-color: #3b82f6; }
    </style>
</head>
<body>

    <div class="container">
        <!-- Login Screen -->
        <div id="loginScreen">
            <h2>Anonymous Chat</h2>
            <p style="text-align:center; font-size:12px; color:#aaa; margin-bottom:15px;">No phone number required. 100% Anonymous.</p>
            <input type="text" id="regUser" placeholder="Choose a Username">
            <input type="password" id="regPass" placeholder="Choose a Password">
            <button class="btn" onclick="register()">Register</button>
            
            <hr style="border-color:#334155; margin: 15px 0;">
            
            <input type="text" id="loginUser" placeholder="Username">
            <input type="password" id="loginPass" placeholder="Password">
            <button class="btn btn-green" onclick="login()">Login</button>
        </div>

        <!-- Main Chat Screen -->
        <div id="chatScreen" class="hidden">
            <div class="chat-header">
                <h3>Hi, <span id="currentUsername"></span></h3>
                <span class="logout" onclick="logout()">Logout</span>
            </div>
            
            <h4 style="margin-bottom: 10px; font-size: 14px; color: #94a3b8;">Inbox (Random Messages)</h4>
            <div class="inbox" id="inbox">
                <!-- Messages will appear here -->
            </div>

            <textarea id="msgText" rows="3" placeholder="Type a message to send to a RANDOM person..."></textarea>
            <button class="btn btn-green" onclick="sendMessage()">Send to Random User</button>
            <button class="btn" onclick="refreshInbox()">Refresh Inbox</button>
        </div>
    </div>

    <script>
        let currentUser = "";

        async function register() {
            let u = document.getElementById('regUser').value;
            let p = document.getElementById('regPass').value;
            if(!u || !p) return alert("Enter username and password");

            let res = await fetch('/api/register', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({username: u, password: p})
            });
            let data = await res.json();
            alert(data.message);
        }

        async function login() {
            let u = document.getElementById('loginUser').value;
            let p = document.getElementById('loginPass').value;
            
            let res = await fetch('/api/login', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({username: u, password: p})
            });
            let data = await res.json();
            
            if(data.status === "success") {
                currentUser = u;
                document.getElementById('loginScreen').classList.add('hidden');
                document.getElementById('chatScreen').classList.remove('hidden');
                document.getElementById('currentUsername').innerText = u;
                refreshInbox();
                // Auto refresh every 5 seconds
                setInterval(refreshInbox, 5000);
            } else {
                alert("Invalid credentials");
            }
        }

        function logout() {
            location.reload();
        }

        async function sendMessage() {
            let msg = document.getElementById('msgText').value;
            if(!msg) return alert("Type a message");

            let res = await fetch('/api/send_random', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({sender: currentUser, message: msg})
            });
            let data = await res.json();
            alert(data.message);
            document.getElementById('msgText').value = "";
        }

        async function refreshInbox() {
            if(!currentUser) return;
            let res = await fetch('/api/inbox/' + currentUser);
            let data = await res.json();
            
            let inbox = document.getElementById('inbox');
            inbox.innerHTML = "";
            
            if(data.messages.length === 0) {
                inbox.innerHTML = "<p style='color:#94a3b8; font-size:12px; text-align:center;'>No messages yet.</p>";
            }
            
            data.messages.forEach(m => {
                let div = document.createElement('div');
                div.className = "msg";
                div.innerHTML = `<div class="sender">From: Anonymous User (${m.sender_id})</div>${m.text}`;
                inbox.appendChild(div);
            });
            inbox.scrollTop = inbox.scrollHeight;
        }
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(HTML_CODE)

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    u = data.get('username')
    p = data.get('password')
    
    if u in users:
        return jsonify({"message": "Username already taken!"})
    
    # Har user ko ek random ID assign karte hain taaki unka username chhupa rahe
    random_id = random.randint(1000, 9999)
    users[u] = {"password": p, "id": f"User_{random_id}"}
    return jsonify({"message": "Registration successful! Please login."})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    u = data.get('username')
    p = data.get('password')
    
    if u in users and users[u]['password'] == p:
        return jsonify({"status": "success"})
    return jsonify({"status": "error"})

@app.route('/api/send_random', methods=['POST'])
def send_random():
    data = request.json
    sender = data.get('sender')
    text = data.get('message')
    
    # Saare users ki list nikalo (khud ko chhod kar)
    other_users = [u for u in users.keys() if u != sender]
    
    if not other_users:
        return jsonify({"message": "No other users online right now. Invite your friends!"})
    
    # Kisi ek random user ko chuno
    receiver = random.choice(other_users)
    
    # Message save karo
    messages.append({
        "to": receiver,
        "sender_id": users[sender]['id'], # Sender ka asli naam nahi, ID jayegi
        "text": text
    })
    
    return jsonify({"message": f"Message sent to a random user!"})

@app.route('/api/inbox/<username>', methods=['GET'])
def inbox(username):
    # Sirf wo messages dikhao jo is user ke liye hain
    my_messages = [m for m in messages if m['to'] == username]
    return jsonify({"messages": my_messages})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
