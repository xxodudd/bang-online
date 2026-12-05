const socket = io();

let myCharacter = null;
let myLatestHand = [];
let mySeat = null;
let handReorderMode = false;
let handMoveSource = null;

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
function bindChat(inputId, buttonId){
  const input = $(inputId);
  const send = ()=>{
    const text = input.value.trim();
    if (!text) return;
    socket.emit("chat:send", { text });
    input.value = "";
  };
  $(buttonId).onclick = send;
  input.addEventListener("keydown", (event)=>{
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      send();
    }
  });
}
bindChat("chatInput", "btnSend");
bindChat("waitingChatInput", "btnWaitingSend");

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
  myLatestHand = [];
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
  myLatestHand = [];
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
    myLatestHand = [];
    handReorderMode = false;
    handMoveSource = null;
    const code = $("currentRoom").innerText.trim() || localStorage.getItem("bang:room");
    if (code && code !== "-") {
      sessionStorage.setItem("bang:reconnectRoom", code);
    }
    sessionStorage.setItem("bang:reconnectToken", reconnectToken);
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
  if ($("waitingScreen").style.display !== "none") {
    renderWaitingPlayers(state);
  }

  if ($("turnSeat")) {
    $("turnSeat").innerText = (state.turnSeat ?? "-");
  }

  if ($("turnSeatView")) {
    const activePlayer = state.players.find(p => p.seat === state.turnSeat);
    $("turnSeatView").textContent = activePlayer?.nick ?? "-";
  }
  const indiansResponder = state.status === "IN_GAME" && state.pending === "INDIANS"
    ? state.players.find(p => p.seat === state.indiansResponderSeat)
    : null;
  const indiansStatus = $("indiansStatus");
  indiansStatus.hidden = !indiansResponder;
  indiansStatus.textContent = indiansResponder
    ? `인디언! ${indiansResponder.nick} 님 응답 대기 중${indiansResponder.connected ? "" : " (연결 끊김)"}`
    : "";
  const jesseChoosing = state.status === "IN_GAME" && state.pending === "JESSE_DRAW";
  const kitChoosing = state.status === "IN_GAME" && state.pending === "KIT_DRAW";
  const luckyReveal = state.status === "IN_GAME" ? state.luckyReveal : null;
  const beerRescue = state.status === "IN_GAME" ? state.beerRescue : null;
  $("btnEndTurn").disabled = !!indiansResponder || jesseChoosing || kitChoosing || !!luckyReveal || !!beerRescue || !!state.deckDraw;
  renderPlayers(state.players, state.turnSeat, state.hostSeat);
  renderPiles(state);
  renderBeerRescue(state.players, beerRescue);
  renderLuckyReveal(state.players, luckyReveal);
  renderKitDraw(state, kitChoosing);
  renderJesseDraw(state, jesseChoosing);
  renderGeneralStore(state);
  if ($("playerCount")) {
    $("playerCount").textContent = `참가자 ${state.players.length}명`;
  }
});
socket.on("log", ({text})=> { addLog(text); notify(); });
socket.on("chat:append", ({nick, text})=>{
  const chatDiv = $("waitingScreen").style.display !== "none" ? $("waitingChatLog") : logDiv;
  const line = document.createElement("div");
  line.textContent = `${nick}: ${text}`;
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

socket.on("hand:update", ({hand, draw})=>{
  const pile = draw && $("pileArea").querySelector(draw.source === "discard" ? ".discard-pile" : ".deck-pile");
  renderHand(hand);
  if (pile) animateDraw(pile, draw.cardId);
});
socket.on("draw:kit-choice", showKitChoices);

socket.on("prompt:respond", ({needs})=>{ openRespondModal(needs); });

socket.on("error", ({message})=>{
  $("btnCreate").disabled = false;
  alert(message);
});

    
// --------- Game state cache & hand UI ---------
let lastState = { players: [], turnSeat: null };
const CARD_SUITS = { heart: "♥", diamond: "♦", spade: "♠", club: "♣" };

$("btnReorderHand").onclick = ()=>{
  handReorderMode = !handReorderMode;
  handMoveSource = null;
  renderHand(myLatestHand);
};

function moveHandCard(cardId, targetId){
  const from = myLatestHand.findIndex(card => card.id === cardId);
  const to = myLatestHand.findIndex(card => card.id === targetId);
  if (from < 0 || to < 0 || from === to) return;
  const [card] = myLatestHand.splice(from, 1);
  myLatestHand.splice(to, 0, card);
  handMoveSource = null;
  renderHand(myLatestHand);
}

function renderHand(hand){
  const incoming = new Map((hand || []).map(card => [card.id, card]));
  myLatestHand = myLatestHand.flatMap(card => {
    const updated = incoming.get(card.id);
    incoming.delete(card.id);
    return updated ? [updated] : [];
  }).concat([...incoming.values()]);
  if (myLatestHand.length < 2) handReorderMode = false;
  if (!handReorderMode || !myLatestHand.some(card => card.id === handMoveSource)) handMoveSource = null;
  const reorderButton = $("btnReorderHand");
  reorderButton.hidden = myLatestHand.length < 2;
  reorderButton.setAttribute("aria-pressed", String(handReorderMode));
  reorderButton.textContent = handReorderMode ? "정렬 완료" : "순서 바꾸기";
  $("handReorderHint").hidden = !handReorderMode;
  const root = $("handArea");
  if(!root) return;
  root.innerHTML = "";
  if (!myLatestHand.length){
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "손패가 없습니다.";
    root.appendChild(empty);
    return;
  }
  myLatestHand.forEach((card)=>{
    const equipmentKey = card.type === "WEAPON" ? card.weapon?.toLowerCase() : card.type?.toLowerCase();
    const equipment = Object.hasOwn(EQUIPMENT_DETAILS, equipmentKey) ? EQUIPMENT_DETAILS[equipmentKey] : null;
    const [name, effect] = equipment ?? [card.name || card.type, HAND_CARD_EFFECTS[card.type]];
    const imageUrl = equipment ? `assets/equipment/${equipmentKey}.webp` : `assets/hand/${equipmentKey}.webp`;
    const item = document.createElement("div");
    item.className = "hand-card";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pill hand-card-play";
    btn.style.userSelect = "none";
    btn.dataset.cardId = card.id || "";
    btn.dataset.cardType = card.type || "";
    btn.title = card.type || card.name || "CARD";
    const label = document.createElement("span");
    label.className = "hand-card-name";
    label.textContent = name;
    btn.append(label);
    const art = document.createElement("img");
    art.alt = "";
    art.draggable = false;
    art.onload = () => btn.classList.add("has-art");
    art.src = imageUrl;
    btn.prepend(art);
    const cardRank = card.rank && Object.hasOwn(CARD_SUITS, card.suit) ? `${card.rank} ${CARD_SUITS[card.suit]}` : "";
    btn.setAttribute("aria-label", `${name} ${cardRank}`.trim());
    if (cardRank) {
      const rank = document.createElement("span");
      rank.className = "card-rank";
      rank.dataset.suit = card.suit;
      rank.textContent = cardRank;
      btn.append(rank);
    }
    btn.draggable = myLatestHand.length > 1;
    btn.ondragstart = event => {
      event.dataTransfer.setData("application/x-bang-hand-card", card.id);
      event.dataTransfer.effectAllowed = "move";
    };
    item.ondragover = event => {
      if (!event.dataTransfer.types.includes("application/x-bang-hand-card")) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
    };
    item.ondrop = event => {
      const source = event.dataTransfer.getData("application/x-bang-hand-card");
      if (!source) return;
      event.preventDefault();
      moveHandCard(source, card.id);
    };
    if (handReorderMode) btn.setAttribute("aria-pressed", String(handMoveSource === card.id));
    btn.onclick = ()=>{
      if (!handReorderMode) return onPlayCard(card);
      if (handMoveSource && handMoveSource !== card.id) return moveHandCard(handMoveSource, card.id);
      handMoveSource = handMoveSource ? null : card.id;
      renderHand(myLatestHand);
    };
    const inspect = () => showCardDetails(name, "효과", effect, btn.classList.contains("has-art") ? imageUrl : "", cardRank);
    item.oncontextmenu = event => { event.preventDefault(); inspect(); };
    const info = document.createElement("button");
    info.type = "button";
    info.className = "hand-card-info";
    info.setAttribute("aria-label", `${name} 카드 효과 보기`);
    info.textContent = "ⓘ";
    info.onclick = inspect;
    item.append(btn, info);
    root.appendChild(item);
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
  else if (type === "PANIC" || type === "CATBALOU"){
    const name = type === "PANIC" ? "강탈!" : "캣 벌로우";
    const candidates = lastState.players.filter(p => p.seat !== mySeat && p.alive && cardRemovalChoices(p).length);
    if (!candidates.length) return alert("선택할 카드가 있는 상대가 없습니다.");
    openTargetPicker(`${name} 대상 선택`, candidates, (seat)=>{
      const target = lastState.players.find(p => p.seat === seat && p.alive);
      const choices = target ? cardRemovalChoices(target) : [];
      if (!choices.length) return alert("대상에게 선택할 카드가 없습니다.");
      openChoicePicker(`${target.nick}의 카드 선택`, choices, (slot)=>{
        socket.emit("action:play", { cardId: card.id, targetSeat: seat, targetSlot: slot });
      });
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
  openChoicePicker(title, candidates.map(p => [p.nick, p.seat]), onPick);
}

function openChoicePicker(title, choices, onPick){
  const body = $("modalBody");
  $("modalTitle").textContent = title;
  body.innerHTML = "";
  choices.forEach(([label, value])=>{
    const b = document.createElement("button");
    b.textContent = label;
    b.style.margin = "4px";
    b.onclick = ()=>{ closeModal(); onPick(value); };
    body.appendChild(b);
  });
  openModal();
}

// Respond modal for Missed! 등
function openRespondModal(needs){
  $("cardDetails").close();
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

const CHARACTER_DETAILS = {
  BART_CASSIDY: ["바트 캐시디", "생명력을 잃을 때마다 잃은 생명력 1당 카드 1장을 뽑습니다."],
  BLACK_JACK: ["블랙 잭", "턴 시작에 뽑은 두 번째 카드를 공개합니다. 하트나 다이아몬드라면 카드 1장을 더 뽑습니다."],
  CALAMITY_JANET: ["캘러미티 재닛", "뱅!을 빗나감!으로, 빗나감!을 뱅!으로 사용할 수 있습니다."],
  EL_GRINGO: ["엘 그링고", "다른 플레이어에게 피해를 받으면 잃은 생명력 1당 그 플레이어의 손패에서 무작위로 카드 1장을 가져옵니다."],
  JESSE_JONES: ["제시 존스", "턴 시작에 거리와 관계없이 다른 생존자 한 명을 골라 손패에서 무작위로 1장을 가져오고, 두 번째 카드는 더미에서 뽑을 수 있습니다. 더미에서 두 장을 뽑아도 됩니다."],
  JOURDONNAIS: ["주르도네", "뱅!을 맞을 때 카드 1장을 펼칩니다. 하트가 나오면 공격을 피합니다."],
  KIT_CARLSON: ["키트 칼슨", "턴 시작에 카드 더미 위의 3장을 보고, 원하는 2장을 가져갑니다. 나머지 1장은 더미 맨 위에 돌려놓습니다."],
  LUCKY_DUKE: ["럭키 듀크", "판정으로 카드를 펼칠 때마다 카드 2장을 펼치고, 그중 판정에 사용할 카드 1장을 직접 선택합니다."],
  PAUL_REGRET: ["폴 리그렛", "다른 플레이어가 자신을 볼 때 거리가 1 늘어납니다."],
  PEDRO_RAMIREZ: ["페드로 라미레즈", "턴 시작에 버린 카드 더미가 있으면 맨 위 카드를 첫 카드로 가져옵니다."],
  ROSE_DOOLAN: ["로즈 둘란", "자신이 다른 플레이어를 볼 때 거리가 1 줄어듭니다."],
  SID_KETCHUM: ["시드 케첨", "손패 2장을 버려 생명력 1을 회복할 수 있습니다."],
  SLAB_THE_KILLER: ["슬랩 더 킬러", "자신의 뱅!을 피하려면 빗나감! 효과가 두 번 필요합니다."],
  SUZY_LAFAYETTE: ["수지 라파예트", "손패가 비면 카드 1장을 뽑습니다."],
  VULTURE_SAM: ["벌쳐 샘", "다른 플레이어가 탈락하면 그 플레이어의 손패와 장착 카드를 가져옵니다."],
  WILLY_THE_KID: ["윌리 더 키드", "자신의 턴에 뱅!을 횟수 제한 없이 사용할 수 있습니다."],
};

function createCharacterProfile(player){
  const details = CHARACTER_DETAILS[player.character];
  if (!details) return null;

  const [name, ability] = details;
  const filename = player.character.toLowerCase();
  const button = document.createElement("button");
  button.type = "button";
  button.className = "character-profile";
  button.setAttribute("aria-label", `${player.nick}의 캐릭터 ${name} 정보`);

  const portrait = document.createElement("img");
  portrait.src = `assets/characters/portraits/${filename}.png`;
  portrait.alt = "";
  const label = document.createElement("span");
  label.textContent = name;
  button.append(portrait, label);
  button.onclick = ()=>{
    const extension = player.character === "WILLY_THE_KID" ? "png" : "webp";
    showCardDetails(name, "능력", ability, `assets/characters/cards/${filename}.${extension}`);
  };
  return button;
}

function renderHealth(hp, maxHp){
  if (!Number.isInteger(hp) || !Number.isInteger(maxHp) || maxHp < 1) {
    return `<span class="player-health" aria-label="체력 정보 없음">—</span>`;
  }

  const filled = Math.max(0, Math.min(hp, maxHp));
  return `<span class="player-health" role="img" aria-label="체력 ${filled}/${maxHp}">
    <span class="heart-filled" aria-hidden="true">${"♥︎".repeat(filled)}</span><span class="heart-empty" aria-hidden="true">${"♡".repeat(maxHp - filled)}</span>
  </span>`;
}

function showCardDetails(name, label, description, imageUrl, rank = ""){
  $("cardDetailsName").textContent = name;
  $("cardDetailsLabel").textContent = label;
  $("cardDetailsDescription").textContent = description;
  $("cardDetailsRank").hidden = !rank;
  $("cardDetailsRank").textContent = rank;
  const image = $("cardDetailsImage");
  image.hidden = !imageUrl;
  if (imageUrl) image.src = imageUrl;
  else image.removeAttribute("src");
  image.alt = `${name} 카드`;
  $("cardDetails").showModal();
}

const EQUIPMENT_DETAILS = {
  barrel: ["술통", "뱅!을 맞을 때 카드 1장을 펼칩니다. 하트가 나오면 빗나감! 효과를 한 번 얻습니다."],
  mustang: ["야생마", "다른 플레이어가 자신을 볼 때 거리가 1 늘어납니다."],
  scope: ["조준경", "자신이 다른 플레이어를 볼 때 거리가 1 줄어듭니다. 거리는 최소 1입니다."],
  jail: ["감옥", "턴 시작에 카드 1장을 펼칩니다. 하트가 나오면 정상적으로 턴을 진행하고, 그 외에는 턴을 건너뜁니다. 판정 후 감옥은 해제됩니다."],
  dynamite: ["다이너마이트", "턴 시작에 카드 1장을 펼칩니다. 스페이드 2~9가 나오면 폭발해 생명력 3을 잃습니다. 그 외에는 왼쪽의 다음 생존자에게 넘어갑니다."],
  volcanic: ["볼캐닉", "사정거리 1. 자신의 턴에 뱅!을 횟수 제한 없이 사용할 수 있습니다."],
  schofield: ["스코필드", "사정거리 2 이내의 플레이어에게 뱅!을 사용할 수 있습니다."],
  remington: ["레밍턴", "사정거리 3 이내의 플레이어에게 뱅!을 사용할 수 있습니다."],
  carbine: ["카빈", "사정거리 4 이내의 플레이어에게 뱅!을 사용할 수 있습니다."],
  winchester: ["윈체스터", "사정거리 5 이내의 플레이어에게 뱅!을 사용할 수 있습니다."],
};

const HAND_CARD_EFFECTS = {
  BANG: "무기 사정거리 안의 상대 한 명을 공격합니다. 상대가 빗나감!으로 막지 못하면 생명력 1을 잃습니다.",
  MISSED: "뱅!이나 기관총 공격에 응수해 피해를 피합니다.",
  BEER: "자신의 생명력을 1 회복합니다. 치명타를 받았을 때도 쓸 수 있으며 생존자가 두 명이면 효과가 없습니다.",
  CATBALOU: "거리와 상관없이 상대 한 명을 골라 무작위 손패 1장이나 앞에 놓인 카드 1장을 버리게 합니다.",
  DUEL: "상대 한 명과 번갈아 뱅!을 냅니다. 먼저 내지 못한 사람이 생명력 1을 잃습니다.",
  GATLING: "카드를 낸 사람을 제외한 생존자는 빗나감!으로 막거나 생명력 1을 잃습니다.",
  INDIANS: "카드를 낸 사람을 제외한 생존자는 뱅!을 내거나 생명력 1을 잃습니다.",
  PANIC: "거리 1 이내의 상대에게서 무작위 손패 1장이나 앞에 놓인 카드 1장을 가져옵니다.",
  SALOON: "살아 있는 플레이어 모두 생명력을 1 회복합니다.",
  STAGECOACH: "카드 더미에서 2장을 뽑습니다.",
  WELLS_FARGO: "카드 더미에서 3장을 뽑습니다.",
  GENERAL_STORE: "생존자 수만큼 카드를 공개하고, 사용한 사람부터 차례대로 한 장씩 고릅니다.",
};

function equipmentSlots(board){
  const slots = [["weapon", board.weapon?.toLowerCase()]];
  slots.push(...["barrel", "mustang", "scope", "jail", "dynamite"]
    .filter(key => board[key]).map(key => [key, key]));
  return slots.filter(([, key]) => Object.hasOwn(EQUIPMENT_DETAILS, key));
}

function cardRemovalChoices(player){
  const choices = equipmentSlots(player.board || {}).map(([slot, key]) => [EQUIPMENT_DETAILS[key][0], slot]);
  if (player.handCount > 0) choices.unshift(["손패 1장 (무작위)", "hand"]);
  return choices;
}

function createEquipmentCards(board){
  const cards = equipmentSlots(board);
  if (!cards.length) return null;

  const group = document.createElement("div");
  group.className = "equipment-cards";
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", "장착 카드");
  for (const [, key] of cards) {
    const [name, description] = EQUIPMENT_DETAILS[key];
    const imageUrl = `assets/equipment/${key}.webp`;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "equipment-card";
    button.setAttribute("aria-label", `${name} 카드 효과 보기`);
    button.title = name;
    const image = document.createElement("img");
    image.src = imageUrl;
    image.alt = "";
    button.append(image);
    button.onclick = () => showCardDetails(name, "효과", description, imageUrl);
    group.append(button);
  }
  return group;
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

    const isSheriff = p.revealedRole === "SHERIFF";
    const roleText = p.revealedRole && !isSheriff
      ? `<br/>역할: ${escapeHtml(ROLE_KR[p.revealedRole] || p.revealedRole)}`
      : "";

    const connectionText = p.connected ? "" : "<br/><span class=\"muted\">연결 끊김</span>";
    const eliminatedText = p.alive ? "" : "<br/><span class=\"muted\">탈락 · 관전 중</span>";
    const handCount = Number.isInteger(p.handCount) ? p.handCount : "?";
    const playerActions =
      mySeat !== null && mySeat === hostSeat && p.seat !== mySeat && p.alive
        ? `<details class="player-actions" name="player-actions">
            <summary aria-label="${escapeHtml(p.nick)} 관리">⋯</summary>
            <button type="button" onclick="kickPlayer(${p.seat})">강제 퇴장</button>
          </details>`
        : "";

    el.innerHTML = `
      <div class="player-name">
        ${isSheriff ? '<span class="sheriff-badge">★ 보안관</span>' : ""}
        <b>${escapeHtml(p.nick)}</b>
        ${playerActions}
      </div>
      ${renderHealth(p.hp, p.maxHp)}<br/>
      <span class="player-hand-count" role="img" aria-label="손패 ${handCount}장"><span aria-hidden="true"><span class="hand-count-icon">🂠</span> ${handCount}</span></span>
      ${roleText}
      ${connectionText}
      ${eliminatedText}
    `;

    const profile = createCharacterProfile(p);
    if (profile) el.prepend(profile);
    const equipment = createEquipmentCards(p.board || {});
    if (equipment) el.append(equipment);

    if (p.seat === mySeat) {
      el.classList.add("me");
    }

    if (turnSeat !== null && turnSeat === p.seat) {
      el.classList.add("turn");
    }

    root.appendChild(el);
  });

}

function renderWaitingPlayers(state){
  const list = $("waitingPlayers");
  const entries = state.players.map(player=>{
    const entry = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = player.nick;
    entry.append(name);
    if (player.seat === state.hostSeat) {
      const badge = document.createElement("strong");
      badge.textContent = "방장";
      entry.append(badge);
    }
    return entry;
  });
  list.replaceChildren(...entries);
  $("waitingPlayerCount").textContent = `${entries.length}명`;
  $("btnStart").disabled = mySeat === null || mySeat !== state.hostSeat;
}

function renderBeerRescue(players, rescue){
  const panel = $("beerRescue");
  panel.hidden = !rescue;
  panel.replaceChildren();
  if (!rescue) return;

  const title = document.createElement("p");
  if (mySeat !== rescue.seat) {
    const player = players.find(p => p.seat === rescue.seat);
    title.textContent = `${player?.nick ?? "플레이어"} 님의 생존 여부를 확인하는 중입니다.`;
    panel.append(title);
    return;
  }

  const canUseBeer = players.filter(p => p.alive).length > 2;
  title.textContent = canUseBeer ? `치명타를 받았어요. 맥주 ${rescue.needed}장을 써서 생존할 수 있어요.`
    : "생존자가 두 명이면 맥주는 효과가 없어요.";
  panel.append(title);
  const actions = document.createElement("div");
  actions.className = "row";
  const addChoice = (label, use)=>{
    const button = document.createElement("button");
    button.type = "button";
    if (use) button.className = "primary";
    button.textContent = label;
    button.onclick = () => socket.emit("damage:beer", { token: rescue.token, use });
    actions.append(button);
  };
  if (canUseBeer) addChoice(`맥주 ${rescue.needed}장 사용`, true);
  addChoice("맥주 없이 진행", false);
  panel.append(actions);
}

function renderLuckyReveal(players, reveal){
  const panel = $("luckyReveal");
  panel.hidden = !reveal;
  panel.replaceChildren();
  if (!reveal) return;

  const canChoose = mySeat === reveal.seat;
  const player = players.find(p => p.seat === reveal.seat);
  const title = document.createElement("p");
  title.textContent = canChoose
    ? `${reveal.reason} 판정 · 사용할 카드를 한 장 선택하세요.`
    : `${player?.nick ?? "럭키 듀크"} 님이 ${reveal.reason} 판정 카드를 고르는 중입니다.`;
  const cards = document.createElement("div");
  cards.className = "hand-area";
  for (const card of reveal.cards) {
    const item = document.createElement(canChoose ? "button" : "span");
    item.className = "pill card-rank";
    item.dataset.suit = card.suit;
    item.textContent = `${card.rank} ${CARD_SUITS[card.suit] ?? ""}`;
    if (canChoose) {
      item.type = "button";
      item.onclick = () => socket.emit("draw:lucky", { cardId: card.id, token: reveal.token });
    }
    cards.append(item);
  }
  panel.append(title, cards);
}

function renderKitDraw(state, choosing){
  const panel = $("kitDraw");
  panel.hidden = !choosing;
  if (!choosing) {
    panel.replaceChildren();
    return;
  }
  if (panel.querySelector(".kit-draw-card")) return;

  const title = document.createElement("p");
  const player = state.players.find(p => p.seat === state.turnSeat);
  title.textContent = `${player?.nick ?? "키트 칼슨"} 님이 가져갈 카드 두 장을 고르는 중입니다.`;
  panel.replaceChildren(title);
}

function showKitChoices({cards, token}){
  if (lastState.pending !== "KIT_DRAW" || mySeat !== lastState.turnSeat) return;
  const panel = $("kitDraw");
  const title = document.createElement("p");
  title.textContent = "키트 칼슨 · 가져갈 카드 두 장을 선택하세요.";
  const options = document.createElement("div");
  options.className = "hand-area";
  const selected = new Set();
  const confirm = document.createElement("button");
  confirm.type = "button";
  confirm.className = "primary kit-draw-confirm";
  confirm.textContent = "선택한 두 장 가져가기";
  confirm.disabled = true;
  confirm.onclick = () => socket.emit("draw:kit", { cardIds: [...selected], token });

  for (const card of cards) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "pill kit-draw-card";
    item.setAttribute("aria-pressed", "false");
    const name = document.createElement("span");
    name.textContent = card.name || card.type;
    const rank = document.createElement("span");
    rank.className = "card-rank";
    rank.dataset.suit = card.suit;
    rank.textContent = `${card.rank} ${CARD_SUITS[card.suit] ?? ""}`;
    item.append(name, rank);
    item.onclick = ()=>{
      if (selected.has(card.id)) selected.delete(card.id);
      else if (selected.size < 2) selected.add(card.id);
      item.setAttribute("aria-pressed", String(selected.has(card.id)));
      confirm.disabled = selected.size !== 2;
    };
    options.append(item);
  }
  panel.replaceChildren(title, options, confirm);
}

function renderJesseDraw(state, choosing){
  const panel = $("jesseDraw");
  panel.hidden = !choosing;
  panel.replaceChildren();
  if (!choosing) return;

  const title = document.createElement("p");
  const jesse = state.players.find(p => p.seat === state.turnSeat);
  if (mySeat !== state.turnSeat) {
    title.textContent = `${jesse?.nick ?? "제시 존스"} 님이 카드를 어디서 가져올지 고르는 중입니다.`;
    panel.append(title);
    return;
  }

  title.textContent = "제시 존스 · 첫 카드를 가져올 상대를 선택하세요.";
  const choices = document.createElement("div");
  choices.className = "row";
  const addChoice = (label, targetSeat)=>{
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.onclick = () => socket.emit("draw:jesse", { targetSeat });
    choices.append(button);
  };
  for (const player of state.players) {
    if (player.seat !== mySeat && player.alive && player.handCount > 0) {
      addChoice(player.nick, player.seat);
    }
  }
  addChoice("카드 더미에서 2장 뽑기", null);
  panel.append(title, choices);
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
  cards.className = "hand-area general-store-cards";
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
  const suit = top && Object.hasOwn(CARD_SUITS, top.suit) ? top.suit : "";
  const draw = state.status === "IN_GAME" && state.turnSeat === mySeat ? state.deckDraw : null;
  const deckTag = draw?.source === "deck" ? "button" : "div";
  const discardTag = draw?.source === "discard" ? "button" : "div";
  const drawHint = draw ? `<small class="draw-hint">한 장 뽑기 · ${draw.remaining}장 남음</small>` : "";

  root.innerHTML = `
    <${deckTag} class="card deck-pile">
      <b>카드 더미</b><br/>
      남은 카드: ${state.deckCount ?? 0}장
      ${deckTag === "button" ? drawHint : ""}
    </${deckTag}>

    <${discardTag} class="card discard-pile">
      <b>버린 더미</b><br/>
      ${
        top
          ? `${escapeHtml(top.name || top.type)}<br/><span class="card-rank" data-suit="${suit}">${escapeHtml(top.rank || "")} ${CARD_SUITS[suit] ?? ""}</span>`
          : `<span class="muted">비어 있음</span>`
      }
      ${discardTag === "button" ? drawHint : ""}
    </${discardTag}>
  `;
  const pileButton = root.querySelector("button");
  if (pileButton) {
    pileButton.type = "button";
    pileButton.onclick = () => {
      pileButton.disabled = true;
      socket.emit("draw:deck", { token: draw.token });
    };
  }
}

function animateDraw(pile, cardId){
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const handCard = [...$("handArea").querySelectorAll(".hand-card-play")].find(card => card.dataset.cardId === cardId);
  if (!handCard) return;

  const from = pile.getBoundingClientRect();
  const to = handCard.getBoundingClientRect();
  const flight = document.createElement("div");
  flight.className = "draw-flight";
  flight.setAttribute("aria-hidden", "true");
  const x = from.x + from.width / 2;
  const y = from.y + from.height / 2;
  flight.style.left = `${x}px`;
  flight.style.top = `${y}px`;
  document.body.append(flight);

  const dx = to.x + to.width / 2 - x;
  const dy = to.y + to.height / 2 - y;
  const duration = 320;
  const move = flight.animate([
    { transform: "translate(-50%, -50%) rotate(-12deg)", opacity: 1 },
    { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) rotate(8deg)`, opacity: 0 },
  ], { duration, easing: "ease-in-out" });
  move.onfinish = move.oncancel = () => flight.remove();
  handCard.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 130, delay: duration - 100, fill: "backwards" });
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
