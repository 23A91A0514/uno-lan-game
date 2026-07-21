/**
 * UNO LAN Multiplayer - Socket.IO Client & UI Controller
 */

document.addEventListener('DOMContentLoaded', () => {
    // Socket.IO Connection Instance
    const socket = io();

    // Local Client State
    let mySid = null;
    let roomCode = null;
    let gameState = null;
    let selectedWildCardId = null;
    let selectedAvatarId = 1;
    let deferredPrompt = null;

    const btnInstallApp = document.getElementById('btn-install-app');

    // PWA BeforeInstallPrompt Event Listener
    window.addEventListener('beforeinstallprompt', (e) => {
        e.preventDefault();
        deferredPrompt = e;
        if (btnInstallApp) {
            btnInstallApp.classList.remove('hidden');
        }
    });

    if (btnInstallApp) {
        btnInstallApp.addEventListener('click', async () => {
            if (deferredPrompt) {
                deferredPrompt.prompt();
                const choice = await deferredPrompt.userChoice;
                if (choice.outcome === 'accepted') {
                    showToast('UNO App installed on Home Screen!', 'success');
                }
                deferredPrompt = null;
                btnInstallApp.classList.add('hidden');
            } else {
                showToast('Tap browser menu (⋮) -> "Add to Home screen"', 'info');
            }
        });
    }

    // DOM Elements
    const views = {
        home: document.getElementById('view-home'),
        lobby: document.getElementById('view-lobby'),
        game: document.getElementById('view-game')
    };

    const inputPlayerName = document.getElementById('input-player-name');
    const inputRoomCode = document.getElementById('input-room-code');
    const btnCreateRoom = document.getElementById('btn-create-room');
    const btnJoinRoom = document.getElementById('btn-join-room');
    const btnStartGame = document.getElementById('btn-start-game');
    const btnLeaveLobby = document.getElementById('btn-leave-lobby');
    const btnCopyCode = document.getElementById('btn-copy-code');
    const btnSoundToggle = document.getElementById('btn-sound-toggle');
    const soundIcon = document.getElementById('sound-icon');
    const lobbyCodeDisplay = document.getElementById('lobby-code-display');
    const lobbyPlayerGrid = document.getElementById('lobby-player-grid');
    const lobbyPlayerCount = document.getElementById('lobby-player-count');
    const headerLanIp = document.getElementById('header-lan-ip');

    // Game Table Elements
    const activeColorName = document.getElementById('active-color-name');
    const gameStatusMessage = document.getElementById('game-status-message');
    const directionIcon = document.getElementById('direction-icon');
    const deckCounter = document.getElementById('deck-counter');
    const topCardElement = document.getElementById('top-card-element');
    const opponentsRing = document.getElementById('opponents-ring');
    const playerHand = document.getElementById('player-hand');
    const handCount = document.getElementById('hand-count');
    const drawDeck = document.getElementById('draw-deck');
    const btnCallUno = document.getElementById('btn-call-uno');
    const btnPassTurn = document.getElementById('btn-pass-turn');

    // Modals
    const modalColorPicker = document.getElementById('modal-color-picker');
    const modalWinner = document.getElementById('modal-winner');
    const winnerNameSubtitle = document.getElementById('winner-name-subtitle');
    const scoreboardBody = document.getElementById('scoreboard-body');
    const btnRematch = document.getElementById('btn-rematch');
    const btnExitGame = document.getElementById('btn-exit-game');

    const AVATARS = { 1: '🦊', 2: '🦁', 3: '🐼', 4: '🤖', 5: '🐉', 6: '🦄' };

    // ---------------------------------------------------------
    // VIEW ROUTING & TOAST UTILITIES
    // ---------------------------------------------------------
    function switchView(targetViewId) {
        Object.keys(views).forEach(key => {
            if (views[key].id === targetViewId) {
                views[key].classList.add('active-view');
            } else {
                views[key].classList.remove('active-view');
            }
        });
    }

    function showToast(message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 3500);
    }

    // ---------------------------------------------------------
    // AUDIO TOGGLE
    // ---------------------------------------------------------
    btnSoundToggle.addEventListener('click', () => {
        const isMuted = soundEngine.toggleMute();
        soundIcon.className = isMuted ? 'fa-solid fa-volume-xmark' : 'fa-solid fa-volume-high';
        showToast(isMuted ? 'Audio Muted' : 'Audio Enabled', 'info');
    });

    // Avatar Selection Handler
    document.querySelectorAll('.avatar-opt').forEach(opt => {
        opt.addEventListener('click', () => {
            document.querySelectorAll('.avatar-opt').forEach(o => o.classList.remove('active'));
            opt.classList.add('active');
            selectedAvatarId = parseInt(opt.getAttribute('data-avatar'));
            soundEngine.playClick();
        });
    });

    // ---------------------------------------------------------
    // SOCKET.IO EVENT LISTENERS
    // ---------------------------------------------------------
    socket.on('connected', (data) => {
        mySid = data.sid;
        if (data.lan_ip) {
            headerLanIp.textContent = `${data.lan_ip}:${data.port}`;
        }
    });

    socket.on('error', (data) => {
        showToast(data.message, 'danger');
    });

    socket.on('room_created', (data) => {
        roomCode = data.room_code;
        lobbyCodeDisplay.textContent = roomCode;
        switchView('view-lobby');
        soundEngine.playJoinLeave();
    });

    socket.on('room_joined', (data) => {
        roomCode = data.room_code;
        lobbyCodeDisplay.textContent = roomCode;
        switchView('view-lobby');
        soundEngine.playJoinLeave();
    });

    socket.on('room_left', () => {
        roomCode = null;
        gameState = null;
        switchView('view-home');
        soundEngine.playJoinLeave();
    });

    socket.on('game_state_update', (state) => {
        gameState = state;

        if (state.status === 'lobby') {
            switchView('view-lobby');
            renderLobby(state);
        } else if (state.status === 'playing') {
            switchView('view-game');
            modalWinner.classList.add('hidden');
            renderGameTable(state);
        } else if (state.status === 'ended') {
            renderGameTable(state);
            renderWinnerModal(state);
        }
    });

    // ---------------------------------------------------------
    // LOBBY RENDERER
    // ---------------------------------------------------------
    function renderLobby(state) {
        lobbyPlayerCount.textContent = state.players.length;
        lobbyPlayerGrid.innerHTML = '';

        const me = state.players.find(p => p.sid === mySid);
        const isHost = me ? me.is_host : false;

        if (isHost) {
            btnStartGame.classList.remove('hidden');
        } else {
            btnStartGame.classList.add('hidden');
        }

        state.players.forEach(p => {
            const card = document.createElement('div');
            card.className = `player-card ${p.is_host ? 'is-host' : ''}`;
            card.innerHTML = `
                ${p.is_host ? '<i class="fa-solid fa-crown host-crown"></i>' : ''}
                <div class="p-avatar">${AVATARS[p.avatar_id] || '🦊'}</div>
                <div class="p-name">${escapeHtml(p.name)}</div>
            `;
            lobbyPlayerGrid.appendChild(card);
        });
    }

    // ---------------------------------------------------------
    // GAME TABLE RENDERER
    // ---------------------------------------------------------
    function renderGameTable(state) {
        // Active Color
        activeColorName.textContent = state.active_color.toUpperCase();
        activeColorName.className = `color-${state.active_color}`;
        document.getElementById('active-color-badge').style.borderColor = `var(--uno-${state.active_color})`;

        // Direction Indicator
        directionIcon.className = state.direction === 1 ? 'fa-solid fa-rotate-right' : 'fa-solid fa-rotate-left';

        // Game Status Message
        gameStatusMessage.textContent = state.last_action || 'Game in progress';

        // Deck Count
        deckCounter.textContent = state.deck_count;

        // Top Discard Card
        if (state.top_discard) {
            renderUnoCard(topCardElement, state.top_discard, false);
        }

        // Render Opponent Ring Seating Layout
        renderOpponents(state);

        // Render Player Hand
        const me = state.players.find(p => p.sid === mySid);
        const isMyTurn = (state.current_turn_sid === mySid);

        if (me && me.hand) {
            handCount.textContent = me.hand.length;
            renderHand(me.hand, isMyTurn, state.top_discard, state.active_color);
        }

        // Pass Turn button visibility
        if (isMyTurn && state.drawn_this_turn) {
            btnPassTurn.classList.remove('hidden');
        } else {
            btnPassTurn.classList.add('hidden');
        }
    }

    // Render Ellipse Seating for Opponents Around Table
    function renderOpponents(state) {
        opponentsRing.innerHTML = '';
        const opponents = state.players.filter(p => p.sid !== mySid);
        const total = opponents.length;
        if (total === 0) return;

        // Elliptical positioning coordinates
        const radiusX = 40; // Percentage
        const radiusY = 35; // Percentage

        opponents.forEach((op, idx) => {
            const angle = (idx / total) * 2 * Math.PI - Math.PI / 2;
            const left = 50 + radiusX * Math.cos(angle);
            const top = 50 + radiusY * Math.sin(angle);

            const isTurn = (state.current_turn_sid === op.sid);
            const seat = document.createElement('div');
            seat.className = `opponent-seat ${isTurn ? 'active-turn' : ''}`;
            seat.style.left = `${left}%`;
            seat.style.top = `${top}%`;

            let catchBtnHtml = '';
            if (op.card_count === 1 && !op.called_uno) {
                catchBtnHtml = `<button class="catch-uno-btn" data-target="${op.sid}">CATCH UNO!</button>`;
            }

            seat.innerHTML = `
                <div class="opponent-avatar-box">
                    ${AVATARS[op.avatar_id] || '🦊'}
                    <span class="opponent-card-count">${op.card_count}</span>
                </div>
                <span class="opponent-name">${escapeHtml(op.name)}</span>
                ${catchBtnHtml}
            `;

            // Catch UNO listener
            const btnCatch = seat.querySelector('.catch-uno-btn');
            if (btnCatch) {
                btnCatch.addEventListener('click', (e) => {
                    e.stopPropagation();
                    socket.emit('catch_uno', { room_code: roomCode, target_sid: op.sid });
                    soundEngine.playUnoCall();
                });
            }

            opponentsRing.appendChild(seat);
        });
    }

    // Render Current Player Hand
    function renderHand(handCards, isMyTurn, topCard, activeColor) {
        playerHand.innerHTML = '';
        handCards.forEach(cardData => {
            const cardEl = document.createElement('div');
            const isPlayable = isMyTurn && canPlayCard(cardData, topCard, activeColor);
            
            renderUnoCard(cardEl, cardData, isPlayable);

            if (isPlayable) {
                cardEl.classList.add('playable');
                cardEl.addEventListener('click', () => handleCardClick(cardData));
            }

            playerHand.appendChild(cardEl);
        });
    }

    function canPlayCard(card, topCard, activeColor) {
        if (!topCard) return true;
        if (card.color === 'wild') return true;
        if (card.color === activeColor) return true;
        if (card.type === topCard.type && card.type !== 'number') return true;
        if (card.type === 'number' && topCard.type === 'number' && card.value === topCard.value) return true;
        return false;
    }

    // Helper to format UNO Card HTML
    function renderUnoCard(cardEl, card, isPlayable) {
        cardEl.className = `uno-card card-${card.color} ${isPlayable ? 'playable' : ''}`;
        
        let displaySymbol = card.value;
        if (card.type === 'skip') displaySymbol = '<i class="fa-solid fa-ban"></i>';
        else if (card.type === 'reverse') displaySymbol = '<i class="fa-solid fa-arrow-rotate-right"></i>';
        else if (card.type === 'draw_two') displaySymbol = '+2';
        else if (card.type === 'wild') displaySymbol = 'WILD';
        else if (card.type === 'wild_draw_four') displaySymbol = '+4';

        cardEl.innerHTML = `
            <div class="card-corner top-left">${displaySymbol}</div>
            <div class="card-center">${displaySymbol}</div>
            <div class="card-corner bottom-right">${displaySymbol}</div>
        `;
    }

    // Handle Player Card Play Click
    function handleCardClick(card) {
        if (card.color === 'wild') {
            selectedWildCardId = card.id;
            modalColorPicker.classList.remove('hidden');
        } else {
            socket.emit('play_card', {
                room_code: roomCode,
                card_id: card.id,
                chosen_color: null
            });
            soundEngine.playCardPlay();
        }
    }

    // Wild Color Selector Modal Handler
    document.querySelectorAll('.color-opt').forEach(btn => {
        btn.addEventListener('click', () => {
            const chosenColor = btn.getAttribute('data-color');
            modalColorPicker.classList.add('hidden');
            if (selectedWildCardId) {
                socket.emit('play_card', {
                    room_code: roomCode,
                    card_id: selectedWildCardId,
                    chosen_color: chosenColor
                });
                selectedWildCardId = null;
                soundEngine.playCardPlay();
            }
        });
    });

    // Draw Card Event
    drawDeck.addEventListener('click', () => {
        if (!gameState || gameState.current_turn_sid !== mySid) {
            showToast("It's not your turn!", 'danger');
            return;
        }
        socket.emit('draw_card', { room_code: roomCode });
        soundEngine.playCardDraw();
    });

    // Pass Turn Event
    btnPassTurn.addEventListener('click', () => {
        socket.emit('pass_turn', { room_code: roomCode });
        soundEngine.playClick();
    });

    // Call UNO Button Event
    btnCallUno.addEventListener('click', () => {
        socket.emit('call_uno', { room_code: roomCode });
        soundEngine.playUnoCall();
        showToast("UNO Called!", 'success');
    });

    // Render Round Winner Modal
    function renderWinnerModal(state) {
        if (!state.winner) return;

        winnerNameSubtitle.textContent = `${state.winner.name} emptied their hand and won the round!`;
        scoreboardBody.innerHTML = '';

        // Sort players by score descending
        const sorted = [...state.players].sort((a, b) => b.score - a.score);
        sorted.forEach((p, idx) => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>#${idx + 1}</td>
                <td>${escapeHtml(p.name)} ${p.sid === state.winner.sid ? '🏆' : ''}</td>
                <td><strong>${p.score} pts</strong></td>
            `;
            scoreboardBody.appendChild(tr);
        });

        const me = state.players.find(p => p.sid === mySid);
        if (me && me.is_host) {
            btnRematch.classList.remove('hidden');
        } else {
            btnRematch.classList.add('hidden');
        }

        modalWinner.classList.remove('hidden');
        soundEngine.playVictory();
    }

    // ---------------------------------------------------------
    // LOBBY & HOME ACTION BUTTONS
    // ---------------------------------------------------------
    btnCreateRoom.addEventListener('click', () => {
        const name = inputPlayerName.value.trim() || 'Host';
        socket.emit('create_room', { player_name: name, avatar_id: selectedAvatarId });
        soundEngine.playClick();
    });

    btnJoinRoom.addEventListener('click', () => {
        const name = inputPlayerName.value.trim() || 'Player';
        const code = inputRoomCode.value.trim().toUpperCase();
        if (!code) {
            showToast("Please enter a room code!", 'danger');
            return;
        }
        socket.emit('join_room', { room_code: code, player_name: name, avatar_id: selectedAvatarId });
        soundEngine.playClick();
    });

    btnStartGame.addEventListener('click', () => {
        socket.emit('start_game', { room_code: roomCode });
        soundEngine.playClick();
    });

    btnLeaveLobby.addEventListener('click', () => {
        socket.emit('leave_room', { room_code: roomCode });
        soundEngine.playClick();
    });

    btnCopyCode.addEventListener('click', () => {
        if (roomCode) {
            navigator.clipboard.writeText(roomCode);
            showToast("Room code copied!", 'success');
            soundEngine.playClick();
        }
    });

    btnRematch.addEventListener('click', () => {
        socket.emit('rematch', { room_code: roomCode });
        soundEngine.playClick();
    });

    btnExitGame.addEventListener('click', () => {
        socket.emit('leave_room', { room_code: roomCode });
        modalWinner.classList.add('hidden');
        switchView('view-home');
        soundEngine.playClick();
    });

    // Helper HTML Escaper
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
});
