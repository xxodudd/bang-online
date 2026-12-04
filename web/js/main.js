const socket = io();

let myCharacter = null;
let myLatestHand = [];
let mySeat = null;

function canUseAsBang(card) {
  return card.type === "BANG" ||
    (myCharacter === "CALAMITY_JANET" && card.type === "MISSED");
}

window.playBangAt = function playBangAt(targetSeat) {
  const bang = (myLatestHand || []).find(canUseAsBang);

  if (!bang) {
    alert("손패에 뱅!으로 사용할 카드가 없습니다.");
    return;
  }

  socket.emit("action:play", {
    cardId: bang.id,
    targetSeat
  });
};

window.playBeer = function(){
  const beer = (myLatestHand || []).find(c => c.type === 'BEER');
  if (!beer) return alert('손패에 맥주가 없습니다.');
  socket.emit('action:play', { cardId: beer.id });
};

window.kickPlayer = function(targetSeat){
  if (!confirm("이 플레이어를 강제 퇴장시키겠습니까? 게임에서는 사망 처리됩니다.")) {
    return;
  }
  socket.emit("player:kick", { targetSeat });
};

const $ = (id)=>document.getElementById(id);

const logDiv = $("log");
const chatDiv = $("log");
const soundToggle = $("soundToggle");

// Restore last nick/room
const lastRoom = localStorage.getItem("bang:room");
if (lastRoom) $("roomCode").value = lastRoom;
// 이전 버전의 공유 재접속 토큰은 탭 간 신원 충돌을 일으키므로 제거한다.
localStorage.removeItem("bang:reconnectToken");

$("btnCreate").onclick = ()=>{
  $("btnCreate").disabled = true;
  const nick = saveNick();
  socket.emit("room:create", { nick });
};
$("btnJoin").onclick = ()=>{
  const code = $("roomCode").value.trim().toUpperCase();
  const nick = saveNick();
  if(!code) return alert("코드를 입력하세요.");
  socket.emit("room:join", { code, nick });
};
$("btnStart").onclick = ()=> socket.emit("game:start");

if ($("btnEndTurn")) {
  $("btnEndTurn").onclick = ()=> socket.emit("turn:end");
}

// Chat actions
$("btnSend").onclick = sendChat;
$("chatInput").addEventListener("keydown", (e)=>{
  if(e.key === "Enter"){
    e.preventDefault();
    sendChat();
  }
});

function sendChat(){
  const text = $("chatInput").value.trim();
  if(!text) return;
  socket.emit("chat:send", { text });
  $("chatInput").value = "";
}

// Copy room code
$("btnCopy").onclick = async ()=>{
  const code = $("currentRoom").innerText.trim();
  if(!code || code === "-") return;
  try {
    await navigator.clipboard.writeText(code);
    toast("방 코드가 복사되었습니다.");
  } catch {
    toast("복사 실패. 수동으로 복사하세요.");
  }
};

    // Leave room (hard disconnect)
$("btnLeave").onclick = ()=>{
  socket.disconnect();
  toast("연결을 종료했습니다. 페이지를 새로고치면 재연결됩니다.");
};

if ($("btnSaveLog")) {
  $("btnSaveLog").onclick = ()=>{
    const text = Array.from(logDiv.children).map(n => n.textContent).join("\n");
    const blob = new Blob([text], {type:"text/plain;charset=utf-8"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `bang-log-${new Date().toISOString().replace(/[:.]/g,'-')}.txt`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
}

// Socket events
socket.on("connect", ()=>{
  toast("서버에 연결되었습니다.");

  const reconnectToken = sessionStorage.getItem("bang:reconnectToken");
  const reconnectRoom = sessionStorage.getItem("bang:reconnectRoom");
  if (reconnectToken && reconnectRoom) {
    socket.emit("room:reconnect", {
      code: reconnectRoom,
      reconnectToken
    });
  }
});
socket.on("disconnect", (r)=>{
  toast("연결이 끊어졌습니다.");
});

socket.on("room:created", ({code, seat, reconnectToken})=>{
  showWaitingScreen();
  mySeat = seat;
  $("currentRoom").innerText = code;
  $("roomCode").value = code;
  localStorage.setItem("bang:room", code);
  sessionStorage.setItem("bang:reconnectRoom", code);
  sessionStorage.setItem("bang:reconnectToken", reconnectToken);
  addLog(`방이 생성되었습니다: ${code}`);
  notify();
});
socket.on("room:joined", ({code, seat, spectator, reconnectToken})=>{
  showWaitingScreen();
  mySeat = seat;
  $("currentRoom").innerText = code;
  localStorage.setItem("bang:room", code);
  if (reconnectToken) {
    sessionStorage.setItem("bang:reconnectRoom", code);
    sessionStorage.setItem("bang:reconnectToken", reconnectToken);
  } else {
    sessionStorage.removeItem("bang:reconnectRoom");
    sessionStorage.removeItem("bang:reconnectToken");
  }

  if (spectator) {
    addLog(`방에 관전자로 참가했습니다: ${code}`);
  } else {
    addLog(`방에 참가했습니다: ${code}`);
  }

  notify();
});

socket.on("seat:update", ({seat, reconnectToken})=>{
  mySeat = seat;
  if (reconnectToken) {
    const code = $("currentRoom").innerText.trim() || localStorage.getItem("bang:room");
    if (code && code !== "-") {
      sessionStorage.setItem("bang:reconnectRoom", code);
    }
    sessionStorage.setItem("bang:reconnectToken", reconnectToken);
  }
  if ($("mySeat")) {
    $("mySeat").innerText = seat ?? "-";
  }
});

socket.on("room:reconnected", ({code, seat})=>{
  mySeat = seat;
  $("currentRoom").innerText = code;
  $("roomCode").value = code;
  showWaitingScreen();
  addLog(`방에 재접속했습니다: ${code}`);
});

socket.on("reconnect:failed", ()=>{
  sessionStorage.removeItem("bang:reconnectRoom");
  sessionStorage.removeItem("bang:reconnectToken");
});

socket.on("player:kicked", ()=>{
  sessionStorage.removeItem("bang:reconnectRoom");
  sessionStorage.removeItem("bang:reconnectToken");
  alert("호스트에 의해 강제 퇴장되었습니다. 이제 관전만 할 수 있습니다.");
});

socket.on("room:update", (state)=>{ lastState = state || lastState;
  if (state.status === "IN_GAME") {
    showGameScreen();
  }
  const STATUS_KR = {
    LOBBY: "대기 중",
    IN_GAME: "게임 중",
    ENDED: "게임 종료"
  };
  if ($("status")) {
    $("status").innerText = STATUS_KR[state.status] || state.status;
  }

  if ($("turnSeat")) {
    $("turnSeat").innerText = (state.turnSeat ?? "-");
  }

  if ($("turnSeatView")) {
    $("turnSeatView").innerText = (state.turnSeat ?? "-");
  }
  const indiansResponder = state.status === "IN_GAME" && state.pending === "INDIANS"
    ? state.players.find(p => p.seat === state.indiansResponderSeat)
    : null;
  const indiansStatus = $("indiansStatus");
  indiansStatus.hidden = !indiansResponder;
  indiansStatus.textContent = indiansResponder
    ? `인디언! ${indiansResponder.nick} 님 응답 대기 중${indiansResponder.connected ? "" : " (연결 끊김)"}`
    : "";
  $("btnEndTurn").disabled = !!indiansResponder;
  renderPlayers(state.players, state.turnSeat, state.hostSeat);
  renderPiles(state);
  renderGeneralStore(state);
  if ($("playerCount")) {
    $("playerCount").textContent = `(${state.players.length}명)`;
  }
});
socket.on("log", ({text})=> { addLog(text); notify(); });
socket.on("chat:append", ({nick, text})=>{
  const line = document.createElement("div");
  line.textContent = `[채팅] ${nick}: ${text}`;
  chatDiv.appendChild(line);
  chatDiv.scrollTop = chatDiv.scrollHeight;
  notify();
});
    
const ROLE_KR = {
  SHERIFF: "보안관",
  DEPUTY: "부관",
  OUTLAW: "무법자",
  RENEGADE: "배신자"
};

socket.on("secret:role", ({role})=>{
  if(role){
    $("roleBadge").style.display="inline-flex";
    $("myRole").textContent = ROLE_KR[role] || role;
  }
});

socket.on('secret:character', ({character}) => {
  console.log('[CHAR]', character);
  myCharacter = character;
  window.myCharacter = character;
});

socket.on("hand:update", ({hand})=>{ renderHand(hand); });

socket.on("prompt:respond", ({needs})=>{ openRespondModal(needs); });

socket.on("error", ({message})=>{
  $("btnCreate").disabled = false;
  alert(message);
});

    
// --------- Game state cache & hand UI ---------
let lastState = { players: [], turnSeat: null };
function renderHand(hand){
  myLatestHand = hand || [];
  const root = $("handArea");
  if(!root) return;
  root.innerHTML = "";
  if(!hand || !hand.length){
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "손패가 없습니다.";
    root.appendChild(empty);
    return;
  }
  hand.forEach((card)=>{
    const btn = document.createElement("button");
    btn.className = "pill";
    btn.style.userSelect = "none";
    btn.dataset.cardId = card.id || "";
    btn.dataset.cardType = card.type || "";
    btn.title = card.type || card.name || "CARD";
    btn.textContent = card.name || card.type || "CARD";
    btn.onclick = ()=>onPlayCard(card);
    root.appendChild(btn);
  });
}

function onPlayCard(card){
  const type = (card.type || "").toUpperCase();

  if (type === "BANG"){
    const candidates = (lastState.players || []).filter(p => p.seat !== mySeat && p.alive);
    if(!candidates.length){
      return alert("유효한 대상이 없습니다.");
    }
    openTargetPicker("Bang! 대상 선택", candidates, (seat)=>{
      socket.emit("action:play", { cardId: card.id, targetSeat: seat });
    });
    return;
  }
  else if (type === "PANIC"){ // 강탈: 거리1 (서버가 거리검증)
    const candidates = (lastState.players || []).filter(p => p.seat !== mySeat && p.alive);
    if(!candidates.length) return alert("유효한 대상이 없습니다.");
    openTargetPicker("강탈 대상 선택", candidates, (seat)=>{
      socket.emit("action:play", { cardId: card.id, targetSeat: seat });
    });
    return;
  }
  else if (type === "DUEL"){ // 결투: 대상 선택
    const candidates = (lastState.players || []).filter(p => p.seat !== mySeat && p.alive);
    if(!candidates.length) return alert("유효한 대상이 없습니다.");
    openTargetPicker("결투 대상 선택", candidates, (seat)=>{
      socket.emit("action:play", { cardId: card.id, targetSeat: seat });
    });
    return;
  }
  else if (type === "INDIANS"){ // 인디언: 대상 없음
    socket.emit("action:play", { cardId: card.id });
    return;
  }
  else if (type === "GATLING"){ // 기관총: 대상 없음
    socket.emit("action:play", { cardId: card.id });
    return;
  }
  else if (type === "CATBALOU"){ // 캣 벌로우: 무제한 거리
    const candidates = (lastState.players || []).filter(p => p.seat !== mySeat && p.alive);
    if(!candidates.length) return alert("유효한 대상이 없습니다.");
    openTargetPicker("캣 벌로우 대상 선택", candidates, (seat)=>{
      socket.emit("action:play", { cardId: card.id, targetSeat: seat });
    });
    return;
  }
  else if (type === "JAIL"){
    const candidates = (lastState.players || []).filter(p => p.seat !== mySeat && p.alive);
    if(!candidates.length) return alert("유효한 대상이 없습니다.");
    openTargetPicker("감옥 대상 선택", candidates, (seat)=>{
      socket.emit("action:play", { cardId: card.id, targetSeat: seat });
    });
    return;
  }

  // 기본: 대상 불필요 카드(맥주 등)
  socket.emit("action:play", { cardId: card.id });
}    

function openTargetPicker(title, candidates, onPick){
  const body = $("modalBody");
  $("modalTitle").textContent = title;
  body.innerHTML = "";
  candidates.forEach(p=>{
    const b = document.createElement("button");
    b.textContent = `${p.nick} (좌석 ${p.seat})`;
    b.style.margin = "4px";
    b.onclick = ()=>{ closeModal(); onPick(p.seat); };
    body.appendChild(b);
  });
  openModal();
}

// Respond modal for Missed! 등
function openRespondModal(needs){
  const body = $("modalBody");
  $("modalTitle").textContent = needs === "MISSED" ? "피격 응수 (Missed!)"
                          : needs === "BANG"   ? "응수 (BANG!)"
                          : "응답 필요";
  body.innerHTML = "";

  if (needs === "MISSED"){
    const has = myLatestHand.find(c =>
      (c.type || "").toUpperCase() === "MISSED" ||
      (myCharacter === "CALAMITY_JANET" && (c.type || "").toUpperCase() === "BANG")
    );
    if(has){
      const use = document.createElement("button");
      use.className = "primary";
      use.textContent = "Missed! 내기";
      use.onclick = ()=>{ closeModal(); socket.emit("action:respond", { cardId: has.id }); };
      body.appendChild(use);
    } else {
      const info = document.createElement("div");
      info.className = "muted"; info.textContent = "Missed! 카드가 없습니다.";
      body.appendChild(info);
    }
  } else if (needs === "BANG"){
    const has = myLatestHand.find(c =>
      (c.type || "").toUpperCase() === "BANG" ||
      (myCharacter === "CALAMITY_JANET" && (c.type || "").toUpperCase() === "MISSED")
    );
    if(has){
      const use = document.createElement("button");
      use.className = "primary";
      use.textContent = "BANG! 내기";
      use.onclick = ()=>{ closeModal(); socket.emit("action:respond", { cardId: has.id }); };
      body.appendChild(use);
    } else {
      const info = document.createElement("div");
      info.className = "muted"; info.textContent = "BANG! 카드가 없습니다.";
      body.appendChild(info);
    }
  }

  const take = document.createElement("button");
  take.className = "danger";
  take.style.marginLeft = "8px";
  take.textContent = "피해 받기";
  take.onclick = ()=>{ closeModal(); socket.emit("action:respond", {}); };
  body.appendChild(take);
  openModal();
}

// ---------------- UI helpers ----------------
function renderPlayers(players, turnSeat, hostSeat){
  const root = $("players");
  root.innerHTML = "";

  const n = players.length;

  const layoutMap = {
    4: [
      { left: "50%", top: "88%" }, // 나
      { left: "16%", top: "52%" },
      { left: "50%", top: "12%" },
      { left: "84%", top: "52%" },
    ],
    5: [
      { left: "50%", top: "88%" }, // 나
      { left: "16%", top: "58%" },
      { left: "35%", top: "14%" },
      { left: "65%", top: "14%" },
      { left: "84%", top: "58%" },
    ],
    6: [
      { left: "50%", top: "88%" }, // 나
      { left: "16%", top: "66%" },
      { left: "20%", top: "28%" },
      { left: "50%", top: "12%" },
      { left: "80%", top: "28%" },
      { left: "84%", top: "66%" },
    ],
    7: [
      { left: "50%", top: "88%" }, // 나
      { left: "15%", top: "68%" },
      { left: "18%", top: "34%" },
      { left: "38%", top: "13%" },
      { left: "62%", top: "13%" },
      { left: "82%", top: "34%" },
      { left: "85%", top: "68%" },
    ],
  };

  const positions = layoutMap[n] || [];

  players.forEach((p)=>{
    const el = document.createElement("div");
    el.className = "card player-card";

    let relativeIndex = p.seat;

    if (mySeat !== null && mySeat !== undefined) {
      relativeIndex = (p.seat - mySeat + n) % n;
    }

    const pos = positions[relativeIndex] || { left: "50%", top: "50%" };

    el.style.left = pos.left;
    el.style.top = pos.top;

    const board = p.board || {};
    const equips = [];

    if (board.weapon && board.weapon !== "Colt45") equips.push(`무기: ${board.weapon}`);
    if (board.barrel) equips.push("술통");
    if (board.mustang) equips.push("야생마");
    if (board.scope) equips.push("조준경");
    if (board.jail) equips.push("감옥");
    if (board.dynamite) equips.push("다이너마이트");

    const equipText = equips.length ? equips.join(" / ") : "장착 없음";

    const roleText =
      p.revealedRole
        ? `<br/>역할: ${ROLE_KR[p.revealedRole] || p.revealedRole}`
        : "";

    const connectionText = p.connected ? "" : "<br/><span class=\"muted\">연결 끊김</span>";
    const eliminatedText = p.alive ? "" : "<br/><span class=\"muted\">탈락 · 관전 중</span>";
    const kickButton =
      mySeat === hostSeat && p.seat !== mySeat && p.alive
        ? `<br/><button type="button" onclick="kickPlayer(${p.seat})">강제 퇴장</button>`
        : "";

    el.innerHTML = `
      <b>${escapeHtml(p.nick)}</b><br/>
      HP ${p.hp}/${p.maxHp ?? "?"}<br/>
      손패 ${p.handCount ?? "?"}장
      ${roleText}
      ${connectionText}
      ${eliminatedText}
      <br/>
      <span class="muted">${escapeHtml(equipText)}</span>
      ${kickButton}
    `;

    if (p.seat === mySeat) {
      el.classList.add("me");
    }

    if (turnSeat !== null && turnSeat === p.seat) {
      el.classList.add("turn");
    }

    root.appendChild(el);
  });

  $("mySeat").innerText = (mySeat ?? "-");
}

function renderGeneralStore(state){
  const panel = $("generalStore");
  const store = state.generalStore;
  panel.hidden = !store;
  panel.replaceChildren();
  if (!store) return;

  const picker = state.players.find(p => p.seat === store.pickerSeat);
  const myChoice = mySeat === store.pickerSeat;
  const title = document.createElement("p");
  title.textContent = myChoice
    ? "잡화점 · 가져갈 카드를 한 장 고르세요."
    : "잡화점 · " + (picker?.nick ?? "다음 플레이어") + " 님이 선택할 차례입니다.";
  panel.appendChild(title);

  const cards = document.createElement("div");
  cards.className = "hand-area";
  for (const card of store.cards) {
    const item = document.createElement(myChoice ? "button" : "span");
    item.className = "pill";
    item.textContent = [card.name, card.rank, card.suit].filter(Boolean).join(" ");
    if (myChoice) {
      item.type = "button";
      item.onclick = () => socket.emit("action:respond", { cardId: card.id });
    }
    cards.appendChild(item);
  }
  panel.appendChild(cards);
}

function renderPiles(state){
  const root = $("pileArea");
  if(!root) return;

  const top = state.topDiscard;

  root.innerHTML = `
    <div class="card">
      <b>🃏 카드 더미</b><br/>
      남은 카드: ${state.deckCount ?? 0}장
    </div>

    <div class="card">
      <b>🗑️ 버린 더미</b><br/>
      ${
        top
          ? `${escapeHtml(top.name || top.type)}<br/><span class="muted">${escapeHtml(top.rank || "")} ${escapeHtml(top.suit || "")}</span>`
          : `<span class="muted">비어 있음</span>`
      }
    </div>
  `;
}

function addLog(text){
  const line = document.createElement("div");
  line.textContent = text;
  logDiv.appendChild(line);
  logDiv.scrollTop = logDiv.scrollHeight;
}

function saveNick(){
  return $("nick").value || "Player";
}

function toast(msg){
  const t = document.createElement("div");
  t.textContent = msg;
  Object.assign(t.style, {
    position:"fixed", right:"16px", bottom:"16px",
    background:"#222", color:"#fff", padding:"10px 14px",
    borderRadius:"10px", fontSize:"13px", opacity:"0.95", zIndex:9999
  });
  document.body.appendChild(t);
  setTimeout(()=>{ t.remove(); }, 1800);
}

function escapeHtml(s){
  return String(s).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}

function showLobbyScreen(){
  $("lobbyPanel").style.display = "flex";
  $("waitingScreen").style.display = "none";
  $("gameScreen").style.display = "none";
}

function showWaitingScreen(){
  $("lobbyPanel").style.display = "none";
  $("waitingScreen").style.display = "flex";
  $("gameScreen").style.display = "none";
}

function showGameScreen(){
  $("lobbyPanel").style.display = "none";
  $("waitingScreen").style.display = "none";
  $("gameScreen").style.display = "flex";
}

// Notification sound (simple WebAudio beep)
let audioCtx;

function openModal(){
  $("modal").style.display = "flex";
}

function closeModal(){
  $("modal").style.display = "none";
}

$("modalCancel").onclick = closeModal;

function notify(){
  if(!soundToggle || !soundToggle.checked) return;
  try{
    if(!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const o = audioCtx.createOscillator();
    const g = audioCtx.createGain();
    o.type = "sine";
    o.frequency.value = 880;
    g.gain.value = 0.02;
    o.connect(g); g.connect(audioCtx.destination);
    o.start();
    setTimeout(()=>{ o.stop(); }, 120);
  }catch(e){ /* ignore */ }
}
