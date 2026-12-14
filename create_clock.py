import os, re, json, time, subprocess, tempfile

# 1. index.html 側の「時計連携」仕様（PeerJS CDN・受信キー・QR形式）を自動解析
index_html = open("index.html", encoding="utf-8").read() if os.path.exists("index.html") else ""

peer_cdn_match = re.search(r'https://[^\s"\']+peerjs[^\s"\']*\.js', index_html)
peer_cdn = peer_cdn_match.group(0) if peer_cdn_match else "https://unpkg.com/peerjs@1.5.4/dist/peerjs.min.js"

# index.html 内の時計連携受信処理付近を抜き出して期待キーを調査
clock_ctx = ""
for m in re.finditer(r"(?:時計連携|clock|peer|ondata|on\(['\"]data['\"])", index_html, re.I):
    start = max(0, m.start() - 300)
    end = min(len(index_html), m.end() + 1200)
    clock_ctx += index_html[start:end] + "\n"

detected_types = re.findall(r"""(?:type|action|event)\s*===?\s*['"]([^'"]+)['"]""", clock_ctx)
primary_type = detected_types[0] if detected_types else "clock_move"

sync_config = {
    "hasPeer": "Peer" in index_html,
    "primaryType": primary_type,
    "allTypes": list(dict.fromkeys(detected_types))
}

CLOCK_HTML = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta name="apple-mobile-web-app-capable" content="yes"><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<title>対面用・将棋対局時計（QR連携対応）</title>
<script src="https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js"></script>
__PEER_SCRIPT_TAG__
<style>
    body { font-family: sans-serif; background-color: #e0e7cd; margin: 0; padding: 0; display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
    
    /* 画面切り替え用の設定 */
    #settings-screen { display: none; padding: 20px; flex-direction: column; align-items: center; justify-content: center; height: 100%; box-sizing: border-box; overflow-y: auto; }
    #settings-screen.active { display: flex; }
    
    .settings-box { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.2); width: 100%; max-width: 400px; text-align: center; margin-top: auto; margin-bottom: auto; }
    .setting-row { margin-bottom: 15px; font-size: 1.1rem; font-weight: bold; text-align: left; }
    select { font-size: 1.1rem; padding: 5px; width: 100%; box-sizing: border-box; margin-top: 5px; }
    
    .player-settings-container { display: flex; gap: 10px; margin-top: 10px; width: 100%; }
    .player-setting { flex: 1; background: #f9f9f9; padding: 10px; border-radius: 8px; border: 1px solid #ddd; }
    .player-setting h4 { margin: 0 0 10px 0; font-size: 1rem; color: #333; text-align: center; }
    .player-setting.sente h4 { color: #2196F3; }
    .player-setting.gote h4 { color: #f44336; }
    .input-group { margin-bottom: 8px; font-size: 0.9rem; font-weight: normal; }
    
    .time-input-col { margin-top: 8px; }
    .time-input-item { display: flex; align-items: center; justify-content: center; gap: 5px; margin-bottom: 8px; font-size: 1rem; }
    .time-input-item select { width: 60%; font-size: 1.2rem; margin: 0; text-align: center; cursor: pointer; }
    
    .input-group select { font-size: 1.2rem; margin-top: 3px; text-align: center; cursor: pointer; }

    .controls { margin-top: 16px; display: flex; gap: 10px; justify-content: center; flex-direction: column; }
    button { padding: 14px 18px; font-size: 1.05rem; font-weight: bold; cursor: pointer; border-radius: 5px; border: none; color: white; width: 100%; }
    
    .btn-start { background-color: #4caf50; }
    .btn-qr { background-color: #1976d2; }
    .btn-reset { background-color: #9e9e9e; }

    .sync-badge { display: inline-block; margin-top: 8px; padding: 5px 12px; border-radius: 999px; font-size: 0.85rem; font-weight: bold; background: #eeeeee; color: #555; }
    .sync-badge.connected { background: #e8f5e9; color: #2e7d32; border: 1px solid #81c784; }

    /* --- 対局画面の基本設定 --- */
    #clock-screen { display: none; flex-direction: column; height: 100%; width: 100%; }
    #clock-screen.active { display: flex; }
    
    .center-bar { height: 70px; background-color: #333; display: flex; align-items: center; justify-content: space-between; padding: 0 10px; user-select: none; z-index: 10; }
    .center-left { flex: 1; display: flex; align-items: center; gap: 8px; }
    #move-counter-display { color: #fff; font-weight: bold; font-size: 1.15rem; margin-left: 6px; white-space: nowrap; }
    .btn-center { flex: 1.5; background-color: transparent; color: #ffeb3b; font-size: 1.25rem; font-weight: bold; margin: 0; padding: 0; border: none; cursor: pointer; height: 100%; display: flex; align-items: center; justify-content: center; white-space: nowrap; transition: opacity 0.2s; }
    .center-right { flex: 1; display: flex; justify-content: flex-end; align-items: center; gap: 6px; }
    .btn-settings { background-color: #555; color: white; font-size: 0.85rem; font-weight: normal; border: none; border-radius: 5px; cursor: pointer; padding: 8px 10px; display: none; box-shadow: 0 2px 4px rgba(0,0,0,0.3); white-space: nowrap; width: auto; }
    .btn-qr-mini { background-color: #1976d2; color: white; font-size: 0.85rem; font-weight: bold; border: none; border-radius: 5px; cursor: pointer; padding: 8px 10px; white-space: nowrap; width: auto; }
    .btn-qr-mini.connected { background-color: #2e7d32; }

    .player { flex: 1; display: flex; align-items: center; justify-content: center; background: #fafafa; cursor: pointer; border: 8px solid transparent; box-sizing: border-box; user-select: none; overflow: hidden; }
    .player.active { background-color: #ffebee; border-color: #f44336; }
    
    .player-content { display: flex; flex-direction: column; align-items: center; justify-content: center; white-space: nowrap; transition: transform 0.3s; }
    
    .time { font-size: clamp(3rem, 18vw, 6rem); font-weight: bold; font-family: monospace; line-height: 1; margin: 10px 0; }
    .mode-label { font-size: 1.2rem; color: #666; font-weight: bold; }
    
    /* 縦画面時の向き（対面：向かい合って座る場合） */
    #top-content { transform: rotate(180deg); }
    #bottom-content { transform: rotate(0deg); }

    /* QR読み取りモーダル */
    #qr-modal { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.85); z-index: 9999; flex-direction: column; align-items: center; justify-content: center; padding: 16px; box-sizing: border-box; }
    #qr-modal.active { display: flex; }
    .qr-box { background: #fff; border-radius: 12px; padding: 16px; width: 100%; max-width: 380px; text-align: center; }
    .qr-box h3 { margin: 0 0 8px 0; font-size: 1.1rem; }
    .qr-video-wrap { position: relative; width: 100%; aspect-ratio: 1 / 1; background: #000; border-radius: 8px; overflow: hidden; }
    #qr-video { width: 100%; height: 100%; object-fit: cover; }
    .qr-guide { position: absolute; inset: 18%; border: 3px solid #4caf50; border-radius: 12px; box-shadow: 0 0 0 9999px rgba(0,0,0,0.35); pointer-events: none; }
    #qr-status { margin: 10px 0; font-size: 0.9rem; color: #333; font-weight: bold; }
    .btn-close-qr { background: #616161; padding: 10px; font-size: 1rem; margin-top: 6px; }

    /* 横画面用のレイアウト */
    @media (orientation: landscape) {
        #clock-screen.active {
            display: grid;
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 70px 1fr;
        }
        
        .center-bar {
            grid-column: 1 / span 2;
            grid-row: 1;
        }
        
        #bottom-area {
            grid-column: 1; /* 左側：先手 */
            grid-row: 2;
        }
        
        #top-area {
            grid-column: 2; /* 右側：後手 */
            grid-row: 2;
        }
        
        #bottom-content { transform: rotate(0deg); } 
        #top-content { transform: rotate(0deg); } 
        
        .time { font-size: clamp(3rem, 12vw, 6rem); }
    }
</style>
</head>
<body>

<div id="settings-screen" class="active">
    <div class="settings-box">
        <h2 style="margin-bottom: 6px;">対局設定</h2>
        <div id="settings-sync-badge" class="sync-badge">⚪ 棋譜アプリ未連携</div>
        <div class="setting-row" style="margin-top: 12px;">
            ルール: 
            <select id="ruleMode">
                <option value="stopwatch">ストップウォッチ方式</option>
                <option value="chess">チェスクロック方式</option>
                <option value="consideration">考慮時間方式</option>
                <option value="fischer">フィッシャー方式</option>
            </select>
        </div>
        
        <div class="setting-row">
            時間の割り当て:
            <div class="player-settings-container">
                <div class="player-setting sente">
                    <h4>▲ 先手</h4>
                    <div class="input-group">
                        持ち時間
                        <div class="time-input-col">
                            <div class="time-input-item">
                                <select id="senteMain1"></select> <span class="label1">時間</span>
                            </div>
                            <div class="time-input-item">
                                <select id="senteMain2"></select> <span class="label2">分</span>
                            </div>
                        </div>
                    </div>
                    <div class="input-group sub-time-box" style="display: none;">
                        <span class="subTimeLabel">秒読み</span>(秒)<br><select id="senteSub"></select>
                    </div>
                    <div class="input-group think-time-box" style="display: none; margin-top: 8px;">
                        考慮時間(秒)<br><select id="senteThinkSec"></select>
                        <div style="margin-top: 4px;">回数(回)<br><select id="senteThinkCount"></select></div>
                    </div>
                </div>
                <div class="player-setting gote">
                    <h4>△ 後手</h4>
                    <div class="input-group">
                        持ち時間
                        <div class="time-input-col">
                            <div class="time-input-item">
                                <select id="goteMain1"></select> <span class="label1">時間</span>
                            </div>
                            <div class="time-input-item">
                                <select id="goteMain2"></select> <span class="label2">分</span>
                            </div>
                        </div>
                    </div>
                    <div class="input-group sub-time-box" style="display: none;">
                        <span class="subTimeLabel">秒読み</span>(秒)<br><select id="goteSub"></select>
                    </div>
                    <div class="input-group think-time-box" style="display: none; margin-top: 8px;">
                        考慮時間(秒)<br><select id="goteThinkSec"></select>
                        <div style="margin-top: 4px;">回数(回)<br><select id="goteThinkCount"></select></div>
                    </div>
                </div>
            </div>
        </div>

        <div class="controls">
            <button class="btn-qr" onclick="openQrScanner()">📷 QR読み取り（棋譜アプリ連携）</button>
            <button class="btn-start" onclick="goToClockScreen()">時計画面へ</button>
            <button class="btn-reset" onclick="resetGame()">時間を初期化</button>
        </div>
    </div>
</div>

<div id="clock-screen">
    <div class="center-bar">
        <div class="center-left">
            <span id="move-counter-display">0手目</span>
        </div>
        <button class="btn-center" id="center-btn-text" onclick="handleCenterClick()">⏸ 一時停止</button>
        <div class="center-right">
            <button class="btn-qr-mini" id="mini-qr-btn" onclick="openQrScanner()">📷 QR連携</button>
            <button class="btn-settings" id="gear-btn" onclick="returnToSettings()">⚙ 設定</button>
        </div>
    </div>

    <!-- 縦画面: 上部 / 横画面: 右側 -->
    <div class="player" id="top-area" onclick="handleAreaClick('top')">
        <div class="player-content" id="top-content">
            <div class="time" id="top-time"></div>
            <div class="mode-label" id="top-label"></div>
        </div>
    </div>
    
    <!-- 縦画面: 下部 / 横画面: 左側 -->
    <div class="player" id="bottom-area" onclick="handleAreaClick('bottom')">
        <div class="player-content" id="bottom-content">
            <div class="time" id="bottom-time"></div>
            <div class="mode-label" id="bottom-label"></div>
        </div>
    </div>
</div>

<!-- QRコード読み取りモーダル -->
<div id="qr-modal">
    <div class="qr-box">
        <h3>棋譜レコーダーのQRを読み取り</h3>
        <div class="qr-video-wrap">
            <video id="qr-video" playsinline muted></video>
            <div class="qr-guide"></div>
        </div>
        <div id="qr-status">カメラを起動しています...</div>
        <button class="btn-close-qr" onclick="closeQrScanner()">閉じる</button>
    </div>
</div>

<script>
    const SYNC_CONFIG = __SYNC_CONFIG_JSON__;
    const ruleMode = document.getElementById('ruleMode');
    const subTimeBoxes = document.querySelectorAll('.sub-time-box');
    const thinkTimeBoxes = document.querySelectorAll('.think-time-box');
    const subTimeLabels = document.querySelectorAll('.subTimeLabel');
    const labels1 = document.querySelectorAll('.label1');
    const labels2 = document.querySelectorAll('.label2');
    const settingsScreen = document.getElementById('settings-screen');
    const clockScreen = document.getElementById('clock-screen');
    const centerBtnText = document.getElementById('center-btn-text');
    const gearBtn = document.getElementById('gear-btn');
    const moveCounterDisplay = document.getElementById('move-counter-display');
    
    let savedTimes = { s1: 0, s2: 10, sSub: 30, g1: 0, g2: 10, gSub: 30 };
    let currentRule = 'stopwatch';
    let myTurn = 1; 
    let activePlayer = 0; 
    let timerId = null;
    let gameState = 'ready';
    let moveCount = 0; 

    let players = {
        1: { mainMin: 0, turnElapsed: 0, mainSec: 0, byo: 0, initialSub: 0, isByoyomi: false, thinkSec: 0, thinkCount: 0, inThinking: false, currentThinkSec: 0 },
        2: { mainMin: 0, turnElapsed: 0, mainSec: 0, byo: 0, initialSub: 0, isByoyomi: false, thinkSec: 0, thinkCount: 0, inThinking: false, currentThinkSec: 0 }
    };

    function createOptions(max) {
        let html = '';
        for(let i=0; i<=max; i++) {
            html += `<option value="${i}">${i}</option>`;
        }
        return html;
    }

    function initSelects(mode) {
        const isFischer = mode === 'fischer';
        const max1 = isFischer ? 59 : 10; 
        
        ['senteMain1', 'goteMain1'].forEach(id => {
            const el = document.getElementById(id);
            const val = el.value; 
            el.innerHTML = createOptions(max1);
            if (val && val <= max1) el.value = val;
        });

        ['senteMain2', 'goteMain2'].forEach(id => {
            const el = document.getElementById(id);
            if(el.options.length === 0) {
                el.innerHTML = createOptions(59);
            }
        });

        ['senteSub', 'goteSub', 'senteThinkSec', 'goteThinkSec'].forEach(id => {
            const el = document.getElementById(id);
            if(el.options.length <= 60) {
                const val = el.value;
                el.innerHTML = createOptions(60);
                if (val && val <= 60) el.value = val;
            }
        });

        ['senteThinkCount', 'goteThinkCount'].forEach(id => {
            const el = document.getElementById(id);
            if(el.options.length === 0) {
                el.innerHTML = createOptions(10);
            }
        });
    }

    function setSelectValue(id, value) {
        const el = document.getElementById(id);
        if (el) el.value = value;
    }

    initSelects('stopwatch');
    setSelectValue('senteMain2', 10);
    setSelectValue('goteMain2', 10);
    setSelectValue('senteSub', 30);
    setSelectValue('goteSub', 30);
    setSelectValue('senteThinkSec', 60);
    setSelectValue('goteThinkSec', 60);
    setSelectValue('senteThinkCount', 1);
    setSelectValue('goteThinkCount', 1);

    const AudioContext = window.AudioContext || window.webkitAudioContext;
    let audioCtx = null;
    let currentOscillator = null;

    function playBeep(type = 'short') {
        if (!audioCtx) audioCtx = new AudioContext();
        if (audioCtx.state === 'suspended') audioCtx.resume();
        
        stopBeep();

        const oscillator = audioCtx.createOscillator();
        const gainNode = audioCtx.createGain();
        
        oscillator.connect(gainNode);
        gainNode.connect(audioCtx.destination);
        
        if (type === 'short') {
            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(880, audioCtx.currentTime); 
            gainNode.gain.setValueAtTime(0.1, audioCtx.currentTime);
            oscillator.start();
            oscillator.stop(audioCtx.currentTime + 0.12); 
        } else if (type === 'long') {
            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(880, audioCtx.currentTime); 
            gainNode.gain.setValueAtTime(0.1, audioCtx.currentTime);
            oscillator.start();
            oscillator.stop(audioCtx.currentTime + 1.05); 
            currentOscillator = oscillator;
        } else if (type === 'timeup') {
            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(440, audioCtx.currentTime); 
            gainNode.gain.setValueAtTime(0.15, audioCtx.currentTime);
            oscillator.start();
            oscillator.stop(audioCtx.currentTime + 1.5); 
        }
    }

    function stopBeep() {
        if (currentOscillator) {
            try { currentOscillator.stop(); } catch(e) {}
            currentOscillator = null;
        }
    }

    function unlockAudio() {
        if (!audioCtx) audioCtx = new AudioContext();
        if (audioCtx.state === 'suspended') audioCtx.resume();
    }

    let wakeLock = null;
    async function requestWakeLock() {
        try {
            if ('wakeLock' in navigator && wakeLock === null) {
                wakeLock = await navigator.wakeLock.request('screen');
            }
        } catch (err) {
            console.warn(`Wake Lockエラー: ${err.message}`);
        }
    }
    function releaseWakeLock() {
        if (wakeLock !== null) {
            wakeLock.release().then(() => { wakeLock = null; });
        }
    }

    ruleMode.addEventListener('change', () => {
        const mode = ruleMode.value;
        const isFischer = mode === 'fischer';
        const isConsideration = mode === 'consideration';

        if (mode === 'stopwatch') {
            subTimeBoxes.forEach(box => box.style.display = 'none');
            thinkTimeBoxes.forEach(box => box.style.display = 'none');
        } else {
            subTimeBoxes.forEach(box => box.style.display = 'block');
            subTimeLabels.forEach(label => label.textContent = isFischer ? '加算' : '秒読み');
            thinkTimeBoxes.forEach(box => box.style.display = isConsideration ? 'block' : 'none');
        }

        labels1.forEach(el => el.textContent = isFischer ? '分' : '時間');
        labels2.forEach(el => el.textContent = isFischer ? '秒' : '分');

        initSelects(mode);

        if (isFischer && currentRule !== 'fischer') {
            savedTimes = {
                s1: document.getElementById('senteMain1').value, s2: document.getElementById('senteMain2').value, sSub: document.getElementById('senteSub').value,
                g1: document.getElementById('goteMain1').value, g2: document.getElementById('goteMain2').value, gSub: document.getElementById('goteSub').value
            };
            setSelectValue('senteMain1', 5); setSelectValue('senteMain2', 0); setSelectValue('senteSub', 5);
            setSelectValue('goteMain1', 5); setSelectValue('goteMain2', 0); setSelectValue('goteSub', 5);
        } else if (!isFischer && currentRule === 'fischer') {
            setSelectValue('senteMain1', savedTimes.s1); setSelectValue('senteMain2', savedTimes.s2); setSelectValue('senteSub', savedTimes.sSub);
            setSelectValue('goteMain1', savedTimes.g1); setSelectValue('goteMain2', savedTimes.g2); setSelectValue('goteSub', savedTimes.gSub);
        }
        
        currentRule = mode;
        applySettings();
    });

    document.querySelectorAll('select').forEach(select => {
        select.addEventListener('change', applySettings);
    });

    function applySettings() {
        const mode = ruleMode.value;
        const isFischer = mode === 'fischer';
        const isConsideration = mode === 'consideration';
        
        const sVal1 = parseInt(document.getElementById('senteMain1').value) || 0;
        const sVal2 = parseInt(document.getElementById('senteMain2').value) || 0;
        const sSub = parseInt(document.getElementById('senteSub').value) || 0;
        const sThinkSec = isConsideration ? (parseInt(document.getElementById('senteThinkSec').value) || 0) : 0;
        const sThinkCount = isConsideration ? (parseInt(document.getElementById('senteThinkCount').value) || 0) : 0;

        const gVal1 = parseInt(document.getElementById('goteMain1').value) || 0;
        const gVal2 = parseInt(document.getElementById('goteMain2').value) || 0;
        const gSub = parseInt(document.getElementById('goteSub').value) || 0;
        const gThinkSec = isConsideration ? (parseInt(document.getElementById('goteThinkSec').value) || 0) : 0;
        const gThinkCount = isConsideration ? (parseInt(document.getElementById('goteThinkCount').value) || 0) : 0;
        
        let sMainSec = 0, gMainSec = 0;
        let sMainMinForDisplay = 0, gMainMinForDisplay = 0;

        if (isFischer) {
            sMainSec = (sVal1 * 60) + sVal2;
            gMainSec = (gVal1 * 60) + gVal2;
        } else {
            sMainSec = (sVal1 * 3600) + (sVal2 * 60);
            gMainSec = (gVal1 * 3600) + (gVal2 * 60);
            sMainMinForDisplay = (sVal1 * 60) + sVal2;
            gMainMinForDisplay = (gVal1 * 60) + gVal2;
        }
        
        players[1] = { mainMin: sMainMinForDisplay, turnElapsed: 0, mainSec: sMainSec, byo: sSub, initialSub: sSub, isByoyomi: false, thinkSec: sThinkSec, thinkCount: sThinkCount, inThinking: false, currentThinkSec: 0 };
        players[2] = { mainMin: gMainMinForDisplay, turnElapsed: 0, mainSec: gMainSec, byo: gSub, initialSub: gSub, isByoyomi: false, thinkSec: gThinkSec, thinkCount: gThinkCount, inThinking: false, currentThinkSec: 0 };
        updateDisplay();
    }

    function formatTime(playerId) {
        let p = players[playerId];
        const mode = ruleMode.value;
        let timeStr = "";
        let labelStr = "";

        if (mode === 'stopwatch') {
            labelStr = "ストップウォッチ";
            if (p.mainMin <= 0 && p.turnElapsed === 0) {
                timeStr = "00:00";
            } else {
                let currentM = p.turnElapsed === 0 ? p.mainMin : p.mainMin - 1;
                let s = p.turnElapsed === 0 ? 0 : 60 - p.turnElapsed;
                let h = Math.floor(currentM / 60);
                let m = currentM % 60;
                
                if (h > 0) {
                    timeStr = `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
                } else {
                    timeStr = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
                }
            }
        } else if (mode === 'consideration') {
            if (p.inThinking) {
                labelStr = `考慮時間 (残${p.thinkCount}回)`;
                let m = Math.floor(p.currentThinkSec / 60);
                let s = p.currentThinkSec % 60;
                timeStr = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
            } else {
                labelStr = p.isByoyomi ? `秒読み (考慮${p.thinkCount}回)` : `考慮時間方式 (考慮${p.thinkCount}回)`;
                let total = p.isByoyomi ? p.byo : p.mainSec;
                let h = Math.floor(total / 3600);
                let m = Math.floor((total % 3600) / 60);
                let s = total % 60;
                
                if (h > 0) {
                    timeStr = `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
                } else {
                    timeStr = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
                }
            }
        } else {
            labelStr = p.isByoyomi ? "秒読み" : (mode === 'fischer' ? "フィッシャー" : "チェスクロック");
            let total = p.isByoyomi ? p.byo : p.mainSec;
            let h = Math.floor(total / 3600);
            let m = Math.floor((total % 3600) / 60);
            let s = total % 60;
            
            if (h > 0) {
                timeStr = `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
            } else {
                timeStr = `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
            }
        }
        return { timeStr, labelStr };
    }

    function updatePlayerArea(pos, playerId) {
        const { timeStr, labelStr } = formatTime(playerId);
        
        document.getElementById(`${pos}-time`).textContent = timeStr;
        document.getElementById(`${pos}-label`).textContent = labelStr;
        
        const isActive = (gameState === 'playing' && activePlayer === playerId);
        const el = document.getElementById(`${pos}-area`);
        el.className = isActive ? 'player active' : 'player';
    }

    function updateDisplay() {
        updatePlayerArea('bottom', myTurn);
        updatePlayerArea('top', 3 - myTurn);
        moveCounterDisplay.textContent = moveCount + "手目";
    }

    function goToClockScreen() {
        unlockAudio(); 
        settingsScreen.classList.remove('active');
        clockScreen.classList.add('active');
        
        if (gameState === 'ready') {
            centerBtnText.style.opacity = '0';
            centerBtnText.style.pointerEvents = 'none';
            gearBtn.style.display = "block";
            moveCount = 0; 
        } else if (gameState === 'paused') {
            centerBtnText.style.opacity = '1';
            centerBtnText.style.pointerEvents = 'auto';
            centerBtnText.textContent = "▶ 再開";
            centerBtnText.style.color = "#ffeb3b";
            gearBtn.style.display = "block";
        }
        updateDisplay();
    }

    function returnToSettings() {
        stopBeep();
        if (gameState === 'playing') pauseGame();
        
        clockScreen.classList.remove('active');
        settingsScreen.classList.add('active');
    }

    function handleCenterClick() {
        unlockAudio();

        if (gameState === 'paused') {
            requestWakeLock();
            gameState = 'playing';
            centerBtnText.textContent = "⏸ 一時停止";
            centerBtnText.style.color = "white";
            gearBtn.style.display = "none";
            startTimer();
        } else if (gameState === 'playing') {
            pauseGame();
        }
    }

    function handleAreaClick(pos) {
        const clickedPlayerId = pos === 'bottom' ? myTurn : (3 - myTurn);

        if (gameState === 'ready') {
            unlockAudio();
            requestWakeLock();
            
            gameState = 'playing';
            activePlayer = clickedPlayerId === 1 ? 2 : 1;
            moveCount = 1; 
            
            centerBtnText.style.opacity = '1';
            centerBtnText.style.pointerEvents = 'auto';
            centerBtnText.textContent = "⏸ 一時停止";
            centerBtnText.style.color = "white";
            gearBtn.style.display = "none";
            startTimer();
            notifyClockSync('start');
            return;
        }

        if (gameState !== 'playing') return;
        
        if (activePlayer === clickedPlayerId) {
            switchTurn(clickedPlayerId);
        }
    }

    function switchTurn(clickedPlayerId) {
        stopBeep();
        let p = players[activePlayer];
        const mode = ruleMode.value;

        if (mode === 'stopwatch') {
            p.turnElapsed = 0;
        } else if (mode === 'chess' || mode === 'consideration') {
            p.inThinking = false;
            if (p.isByoyomi) p.byo = p.initialSub;
        } else if (mode === 'fischer') {
            p.mainSec += p.initialSub;
        }
        
        activePlayer = activePlayer === 1 ? 2 : 1;
        moveCount++; 
        updateDisplay();
        notifyClockSync('move');
    }

    function startTimer() {
        if (timerId) clearInterval(timerId);
        timerId = setInterval(() => {
            let p = players[activePlayer];
            const mode = ruleMode.value;

            if (mode === 'stopwatch') {
                if (p.mainMin > 0) {
                    p.turnElapsed++;
                    let secLeft = 60 - p.turnElapsed;
                    
                    if (p.mainMin < 10 && p.mainMin > 1) {
                        if (secLeft === 30 || secLeft === 20 || secLeft === 10 || secLeft === 5 || secLeft === 0) {
                            playBeep('short');
                        }
                    } else if (p.mainMin === 1) {
                        if (secLeft === 30 || secLeft === 20 || (secLeft <= 10 && secLeft >= 6)) {
                            playBeep('short');
                        } else if (secLeft <= 5 && secLeft >= 0) {
                            playBeep('long');
                        }
                    }

                    if (p.turnElapsed >= 60) {
                        p.mainMin--;
                        p.turnElapsed = 0;
                    }
                } else {
                    timeUp(activePlayer === 1 ? '後手' : '先手');
                    return;
                }
            } else if (mode === 'chess') {
                if (!p.isByoyomi) {
                    p.mainSec--;
                    if (p.mainSec <= 0) {
                        if (p.initialSub > 0) {
                            p.isByoyomi = true;
                            p.byo = p.initialSub;
                            playBeep('short');
                        } else {
                            timeUp(activePlayer === 1 ? '後手' : '先手');
                            return;
                        }
                    }
                } else {
                    p.byo--;
                    let sec = p.byo;
                    if (sec === 30 || sec === 20 || (sec <= 10 && sec >= 6)) {
                        playBeep('short');
                    } else if (sec <= 5 && sec >= 0) {
                        playBeep('long');
                    }

                    if (p.byo <= 0) {
                        timeUp(activePlayer === 1 ? '後手' : '先手');
                        return;
                    }
                }
            } else if (mode === 'consideration') {
                if (!p.isByoyomi) {
                    p.mainSec--;
                    if (p.mainSec <= 0) {
                        if (p.initialSub > 0) {
                            p.isByoyomi = true;
                            p.byo = p.initialSub;
                            playBeep('short');
                        } else {
                            timeUp(activePlayer === 1 ? '後手' : '先手');
                            return;
                        }
                    }
                } else if (p.inThinking) {
                    p.currentThinkSec--;
                    let sec = p.currentThinkSec;

                    if (sec === 30 || sec === 20 || sec === 10 || sec === 5 || sec === 0) {
                        playBeep('short');
                    }

                    if (p.currentThinkSec <= 0) {
                        if (p.thinkCount > 0) {
                            p.thinkCount--;
                            p.currentThinkSec = p.thinkSec;
                            playBeep('short');
                        } else {
                            p.inThinking = false;
                            p.byo = p.initialSub;
                        }
                    }
                } else {
                    p.byo--;
                    let sec = p.byo;

                    if (sec <= 0) {
                        if (p.thinkCount > 0) {
                            p.thinkCount--;
                            p.inThinking = true;
                            p.currentThinkSec = p.thinkSec;
                            playBeep('short');
                        } else {
                            timeUp(activePlayer === 1 ? '後手' : '先手');
                            return;
                        }
                    } else {
                        if (p.thinkCount > 0) {
                            if (sec === 30 || sec === 20 || sec === 10 || sec === 5) {
                                playBeep('short');
                            }
                        } else {
                            if (sec <= 10 && sec >= 6) {
                                playBeep('short');
                            } else if (sec <= 5 && sec >= 0) {
                                playBeep('long');
                            }
                        }
                    }
                }
            } else if (mode === 'fischer') {
                p.mainSec--;
                let sec = p.mainSec;

                if (sec === 60 || sec === 30 || sec === 20 || (sec <= 10 && sec >= 6)) {
                    playBeep('short');
                } else if (sec <= 5 && sec >= 0) {
                    playBeep('long');
                }

                if (p.mainSec <= 0) {
                    timeUp(activePlayer === 1 ? '後手' : '先手');
                    return;
                }
            }
            updateDisplay();
        }, 1000);
        updateDisplay();
    }

    function pauseGame() {
        stopBeep();
        clearInterval(timerId);
        timerId = null;
        gameState = 'paused';
        releaseWakeLock(); 
        centerBtnText.textContent = "▶ 再開";
        centerBtnText.style.color = "#ffeb3b";
        gearBtn.style.display = "block";
        updateDisplay();
        notifyClockSync('pause');
    }

    function resetGame() {
        stopBeep();
        clearInterval(timerId);
        timerId = null;
        gameState = 'ready';
        activePlayer = 0;
        moveCount = 0; 
        releaseWakeLock(); 
        
        centerBtnText.style.opacity = '0';
        centerBtnText.style.pointerEvents = 'none';
        
        applySettings();
        notifyClockSync('reset');
        alert("時間を初期化しました。");
    }

    function timeUp(winner) {
        stopBeep();
        clearInterval(timerId);
        timerId = null;
        gameState = 'ready';
        activePlayer = 0;
        releaseWakeLock(); 
        
        playBeep('timeup'); 
        notifyClockSync('timeup', winner);
        
        updateDisplay(); 
        setTimeout(() => {
            alert(`時間切れ！ ${winner}の勝ちです。`);
            returnToSettings();
            moveCount = 0;
            centerBtnText.style.opacity = '0';
            centerBtnText.style.pointerEvents = 'none';
            gearBtn.style.display = 'block';
            applySettings();
        }, 100);
    }

    /* ==========================================
       QRコード読み取り＆棋譜レコーダー自動連携
       ========================================== */
    let peer = null;
    let peerConn = null;
    let linkedTargetId = "";
    let qrStream = null;
    let qrScanTimer = null;
    const bcChannel = ('BroadcastChannel' in window) ? new BroadcastChannel('shogi_clock_sync') : null;

    function updateSyncBadge(connected, label) {
        const badge = document.getElementById('settings-sync-badge');
        const miniBtn = document.getElementById('mini-qr-btn');
        if (connected) {
            badge.textContent = `🟢 ${label || '棋譜アプリと連携中'}`;
            badge.classList.add('connected');
            miniBtn.textContent = '🟢 連携中';
            miniBtn.classList.add('connected');
        } else {
            badge.textContent = `⚪ ${label || '棋譜アプリ未連携'}`;
            badge.classList.remove('connected');
            miniBtn.textContent = '📷 QR連携';
            miniBtn.classList.remove('connected');
        }
    }

    function parseQrPayload(rawText) {
        const txt = (rawText || "").trim();
        try {
            const obj = JSON.parse(txt);
            return obj.peerId || obj.peer_id || obj.id || obj.room || obj.targetId || txt;
        } catch (e) {}
        try {
            if (txt.startsWith("http://") || txt.startsWith("https://")) {
                const u = new URL(txt);
                return u.searchParams.get("peer") || u.searchParams.get("id") || u.searchParams.get("room") || txt;
            }
        } catch (e) {}
        return txt;
    }

    function connectToRecorder(rawQrText) {
        const targetId = parseQrPayload(rawQrText);
        if (!targetId) return;
        linkedTargetId = targetId;

        if (typeof Peer !== 'undefined') {
            if (peer) {
                try { peer.destroy(); } catch (e) {}
            }
            peer = new Peer();
            peer.on('open', () => {
                peerConn = peer.connect(targetId, { reliable: true });
                peerConn.on('open', () => {
                    updateSyncBadge(true, `連携完了 (${targetId.slice(0, 6)}...)`);
                    notifyClockSync('connected');
                });
                peerConn.on('data', (data) => {
                    if (data && (data.type === 'undo' || data.action === 'undo')) {
                        if (moveCount > 0) moveCount--;
                        updateDisplay();
                    }
                });
                peerConn.on('close', () => {
                    updateSyncBadge(false, '接続が切れました（再読取可）');
                });
            });
            peer.on('error', () => {
                updateSyncBadge(true, `ID読取済 (${targetId.slice(0, 8)})`);
            });
        } else {
            updateSyncBadge(true, `ID読取済 (${targetId.slice(0, 8)})`);
        }
        notifyClockSync('connected');
    }

    function notifyClockSync(eventKind, extraInfo = "") {
        const payload = {
            type: SYNC_CONFIG.primaryType || 'clock_move',
            action: eventKind,
            event: eventKind,
            targetId: linkedTargetId,
            moveCount: moveCount,
            activePlayer: activePlayer,
            turn: activePlayer === 1 ? 'sente' : (activePlayer === 2 ? 'gote' : 'none'),
            senteTime: formatTime(1).timeStr,
            goteTime: formatTime(2).timeStr,
            extra: extraInfo,
            timestamp: Date.now()
        };

        if (peerConn && peerConn.open) {
            try { peerConn.send(payload); } catch (e) {}
        }
        if (bcChannel) {
            try { bcChannel.postMessage(payload); } catch (e) {}
        }
        try {
            localStorage.setItem('shogi_clock_event', JSON.stringify(payload));
        } catch (e) {}
    }

    async function openQrScanner() {
        unlockAudio();
        const modal = document.getElementById('qr-modal');
        const video = document.getElementById('qr-video');
        const statusEl = document.getElementById('qr-status');
        modal.classList.add('active');
        statusEl.textContent = "カメラを起動しています...";

        try {
            qrStream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: { ideal: "environment" } },
                audio: false
            });
            video.srcObject = qrStream;
            await video.play();
            statusEl.textContent = "棋譜アプリのQRコードを枠内に映してください";

            const canvas = document.createElement('canvas');
            const ctx = canvas.getContext('2d', { willReadFrequently: true });
            let detector = null;
            if ('BarcodeDetector' in window) {
                try { detector = new BarcodeDetector({ formats: ['qr_code'] }); } catch (e) {}
            }

            qrScanTimer = setInterval(async () => {
                if (!video.videoWidth || !video.videoHeight) return;
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
                ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

                let foundText = "";
                if (typeof jsQR === 'function') {
                    const imgData = ctx.getImageData(0, 0, canvas.width, canvas.height);
                    const code = jsQR(imgData.data, canvas.width, canvas.height, { inversionAttempts: "dontInvert" });
                    if (code && code.data) foundText = code.data;
                }
                if (!foundText && detector) {
                    try {
                        const codes = await detector.detect(canvas);
                        if (codes && codes.length > 0) foundText = codes[0].rawValue;
                    } catch (e) {}
                }

                if (foundText) {
                    playBeep('short');
                    statusEl.textContent = "✅ QRコードを読み取りました！";
                    closeQrScanner();
                    connectToRecorder(foundText);
                }
            }, 250);
        } catch (err) {
            statusEl.textContent = "カメラを起動できませんでした（HTTPS環境・カメラ許可を確認してください）";
        }
    }

    function closeQrScanner() {
        if (qrScanTimer) {
            clearInterval(qrScanTimer);
            qrScanTimer = null;
        }
        if (qrStream) {
            qrStream.getTracks().forEach(t => t.stop());
            qrStream = null;
        }
        const video = document.getElementById('qr-video');
        if (video) video.srcObject = null;
        document.getElementById('qr-modal').classList.remove('active');
    }

    // URLパラメータに ?peer=... がある場合は自動接続
    (function autoConnectFromQuery() {
        const params = new URLSearchParams(window.location.search);
        const qPeer = params.get('peer') || params.get('id') || params.get('room');
        if (qPeer) connectToRecorder(qPeer);
    })();
</script>
</body>
</html>
"""

peer_tag = f'<script src="{peer_cdn}"></script>' if sync_config["hasPeer"] else f'<script src="{peer_cdn}"></script>'
final_html = CLOCK_HTML.replace("__PEER_SCRIPT_TAG__", peer_tag).replace("__SYNC_CONFIG_JSON__", json.dumps(sync_config, ensure_ascii=False))

# JS 構文エラーがないか node --check で事前検証
scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", final_html, flags=re.S)
with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as tf:
    tf.write("\n;\n".join(scripts))
    tf.flush()
    res = subprocess.run(["node", "--check", tf.name], capture_output=True, text=True)
    if res.returncode != 0:
        print("❌ JS構文チェックエラー:", res.stderr)
        raise SystemExit(1)

open("clock.html", "w", encoding="utf-8").write(final_html)

# オフラインでも使えるよう sw.js のキャッシュ対象に clock.html と QR/PeerJS を追加
if os.path.exists("sw.js"):
    sw = open("sw.js", encoding="utf-8").read()
    ver = int(time.time())
    sw = re.sub(r'CACHE_NAME = "[^"]+"', f'CACHE_NAME = "shogi-fast-v{ver}"', sw)
    if "./clock.html" not in sw:
        sw = sw.replace('"./index.html"', f'"./index.html", "./clock.html", "https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js", "{peer_cdn}"')
    open("sw.js", "w", encoding="utf-8").write(sw)

print("✅ QRコード読み取り＆自動連携付きの clock.html を生成しました！")
