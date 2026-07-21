"""
UNO LAN Multiplayer Server
Flask + Flask-SocketIO (Threading mode) Backend
"""

import os
import socket
import random
import string
from typing import Dict
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from uno_engine import UnoGame

app = Flask(__name__)
app.config['SECRET_KEY'] = 'uno_lan_game_secret_2026'

# Configure SocketIO with threading async mode as required (no Eventlet)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# In-memory storage for active UNO game rooms
# Key: room_code (str), Value: UnoGame instance
ROOMS: Dict[str, UnoGame] = {}

def get_lan_ip() -> str:
    """Detects local network IPv4 address for Hotspot/LAN sharing."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

def generate_room_code(length: int = 4) -> str:
    """Generates a unique 4-character uppercase room code."""
    while True:
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))
        if code not in ROOMS:
            return code

def broadcast_game_state(room_code: str):
    """Sends individualized state update to each player in the room."""
    game = ROOMS.get(room_code)
    if not game:
        return
    for player in game.players:
        state = game.get_state_for_player(player.sid)
        emit('game_state_update', state, room=player.sid)

@app.route('/')
def index():
    """Renders the main single-page UNO application."""
    lan_ip = get_lan_ip()
    port = 5000
    return render_template('index.html', lan_ip=lan_ip, port=port)

@app.route('/api/info')
def network_info():
    """API endpoint to query LAN network information."""
    return jsonify({
        'lan_ip': get_lan_ip(),
        'port': 5000,
        'url': f"http://{get_lan_ip()}:5000"
    })

# ---------------------------------------------------------
# SOCKET.IO EVENT HANDLERS
# ---------------------------------------------------------

@socketio.on('connect')
def handle_connect():
    lan_ip = get_lan_ip()
    emit('connected', {
        'sid': request.sid,
        'lan_ip': lan_ip,
        'port': 5000
    })

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    # Search all rooms for disconnecting player
    for room_code, game in list(ROOMS.items()):
        player = game.get_player(sid)
        if player:
            game.remove_player(sid)
            leave_room(room_code)
            if not game.players:
                # Cleanup empty room
                del ROOMS[room_code]
            else:
                broadcast_game_state(room_code)
            break

@socketio.on('create_room')
def handle_create_room(data):
    player_name = data.get('player_name', 'Host').strip() or 'Host'
    avatar_id = int(data.get('avatar_id', 1))

    room_code = generate_room_code()
    game = UnoGame(room_code)
    player = game.add_player(request.sid, player_name, avatar_id=avatar_id)

    ROOMS[room_code] = game
    join_room(room_code)

    emit('room_created', {
        'room_code': room_code,
        'player_sid': request.sid,
        'lan_ip': get_lan_ip()
    })
    broadcast_game_state(room_code)

@socketio.on('join_room')
def handle_join_room(data):
    room_code = data.get('room_code', '').strip().upper()
    player_name = data.get('player_name', 'Player').strip() or 'Player'
    avatar_id = int(data.get('avatar_id', 1))

    game = ROOMS.get(room_code)
    if not game:
        emit('error', {'message': f'Room "{room_code}" not found!'})
        return

    if len(game.players) >= 10:
        emit('error', {'message': 'Room is full! Maximum 10 players allowed.'})
        return

    if game.status == 'playing':
        emit('error', {'message': 'Game is already in progress for this room!'})
        return

    join_room(room_code)
    game.add_player(request.sid, player_name, avatar_id=avatar_id)

    emit('room_joined', {
        'room_code': room_code,
        'player_sid': request.sid
    })
    broadcast_game_state(room_code)

@socketio.on('start_game')
def handle_start_game(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if not game:
        emit('error', {'message': 'Room not found.'})
        return

    player = game.get_player(request.sid)
    if not player or not player.is_host:
        emit('error', {'message': 'Only the host can start the game!'})
        return

    if not game.start_game():
        emit('error', {'message': 'Need between 2 and 10 players to start!'})
        return

    broadcast_game_state(room_code)

@socketio.on('play_card')
def handle_play_card(data):
    room_code = data.get('room_code')
    card_id = data.get('card_id')
    chosen_color = data.get('chosen_color')

    game = ROOMS.get(room_code)
    if not game or game.status != 'playing':
        return

    success, msg = game.play_card(request.sid, card_id, chosen_color)
    if not success:
        emit('error', {'message': msg})
        return

    broadcast_game_state(room_code)

@socketio.on('draw_card')
def handle_draw_card(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if not game or game.status != 'playing':
        return

    success, msg, drawn_data = game.player_draw_card(request.sid)
    if not success:
        emit('error', {'message': msg})
        return

    broadcast_game_state(room_code)

@socketio.on('pass_turn')
def handle_pass_turn(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if not game or game.status != 'playing':
        return

    success, msg = game.pass_turn(request.sid)
    if not success:
        emit('error', {'message': msg})
        return

    broadcast_game_state(room_code)

@socketio.on('call_uno')
def handle_call_uno(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if not game or game.status != 'playing':
        return

    success, msg = game.call_uno(request.sid)
    if not success:
        emit('error', {'message': msg})
        return

    broadcast_game_state(room_code)

@socketio.on('catch_uno')
def handle_catch_uno(data):
    room_code = data.get('room_code')
    target_sid = data.get('target_sid')
    game = ROOMS.get(room_code)
    if not game or game.status != 'playing':
        return

    success, msg = game.catch_uno(request.sid, target_sid)
    if not success:
        emit('error', {'message': msg})
        return

    broadcast_game_state(room_code)

@socketio.on('leave_room')
def handle_leave_room(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if game:
        game.remove_player(request.sid)
        leave_room(room_code)
        if not game.players:
            del ROOMS[room_code]
        else:
            broadcast_game_state(room_code)
    emit('room_left', {})

@socketio.on('rematch')
def handle_rematch(data):
    room_code = data.get('room_code')
    game = ROOMS.get(room_code)
    if not game:
        return
    player = game.get_player(request.sid)
    if not player or not player.is_host:
        emit('error', {'message': 'Only the host can initiate a rematch!'})
        return
    game.rematch()
    broadcast_game_state(room_code)

if __name__ == '__main__':
    lan_ip = get_lan_ip()
    port = 5000
    print("============================================================")
    print("       PROFESSIONAL UNO LAN MULTIPLAYER GAME SERVER         ")
    print("============================================================")
    print(f" Local Access:   http://localhost:{port}")
    print(f" LAN / Hotspot:  http://{lan_ip}:{port}")
    print(" Share the LAN URL with friends on the same Wi-Fi/Hotspot!")
    print("============================================================")
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
