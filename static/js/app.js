/**
 * ═══════════════════════════════════════════════════════════
 * HỆ THỐNG GIÁM SÁT GIAO THÔNG - Dashboard JavaScript
 * Real-time updates via Server-Sent Events (SSE)
 * ═══════════════════════════════════════════════════════════
 */

// ─── DOM Elements ──────────────────────────────────────
const elements = {
    totalCount:     document.getElementById('totalCount'),
    countDown:      document.getElementById('countDown'),
    countUp:        document.getElementById('countUp'),
    activeTracking: document.getElementById('activeTracking'),
    avgSpeed:       document.getElementById('avgSpeed'),
    maxSpeed:       document.getElementById('maxSpeed'),
    violations:     document.getElementById('violations'),
    fpsBadge:       document.getElementById('fpsBadge'),
    lastUpdated:    document.getElementById('lastUpdated'),
    frameCount:     document.getElementById('frameCount'),
    eventsBody:     document.getElementById('eventsBody'),
    classificationBars: document.getElementById('classificationBars'),
    classDown:      document.getElementById('classDown'),
    classUp:        document.getElementById('classUp'),
    speedChart:     document.getElementById('speedChart'),
};

// ─── Speed Chart (Simple Canvas) ───────────────────────
const speedHistory = [];
const MAX_CHART_POINTS = 60;

function drawSpeedChart() {
    const canvas = elements.speedChart;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width - 48;
    canvas.height = 180;

    const W = canvas.width;
    const H = canvas.height;
    const padding = { top: 20, right: 20, bottom: 30, left: 45 };

    // Clear
    ctx.clearRect(0, 0, W, H);

    if (speedHistory.length < 2) {
        ctx.fillStyle = '#64748b';
        ctx.font = '13px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('Đang chờ dữ liệu vận tốc...', W / 2, H / 2);
        return;
    }

    const chartW = W - padding.left - padding.right;
    const chartH = H - padding.top - padding.bottom;
    const maxVal = Math.max(...speedHistory, 80);

    // Grid lines
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
        const y = padding.top + (chartH / 4) * i;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(W - padding.right, y);
        ctx.stroke();

        // Y-axis labels
        const val = Math.round(maxVal - (maxVal / 4) * i);
        ctx.fillStyle = '#64748b';
        ctx.font = '10px Inter, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(val + '', padding.left - 8, y + 3);
    }

    // Gradient fill
    const gradient = ctx.createLinearGradient(0, padding.top, 0, H - padding.bottom);
    gradient.addColorStop(0, 'rgba(6, 182, 212, 0.3)');
    gradient.addColorStop(1, 'rgba(6, 182, 212, 0.0)');

    // Data points
    const step = chartW / (Math.max(speedHistory.length - 1, 1));

    // Fill area
    ctx.beginPath();
    ctx.moveTo(padding.left, H - padding.bottom);
    speedHistory.forEach((val, i) => {
        const x = padding.left + step * i;
        const y = padding.top + chartH * (1 - val / maxVal);
        if (i === 0) ctx.lineTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.lineTo(padding.left + step * (speedHistory.length - 1), H - padding.bottom);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    // Line
    ctx.beginPath();
    speedHistory.forEach((val, i) => {
        const x = padding.left + step * i;
        const y = padding.top + chartH * (1 - val / maxVal);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = '#06b6d4';
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.stroke();

    // Danger threshold line
    const dangerY = padding.top + chartH * (1 - 80 / maxVal);
    if (dangerY > padding.top) {
        ctx.setLineDash([5, 5]);
        ctx.strokeStyle = 'rgba(239, 68, 68, 0.5)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(padding.left, dangerY);
        ctx.lineTo(W - padding.right, dangerY);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = '#ef4444';
        ctx.font = '9px Inter, sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText('Ngưỡng nguy hiểm', W - padding.right - 100, dangerY - 4);
    }

    // X-axis label
    ctx.fillStyle = '#64748b';
    ctx.font = '10px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('Thời gian →', W / 2, H - 4);

    // Y-axis label
    ctx.save();
    ctx.translate(12, H / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText('km/h', 0, 0);
    ctx.restore();
}

// ─── Classification Bars ───────────────────────────────
const classColors = {
    'Ô tô':     'bar-car',
    'Xe máy':   'bar-motorcycle',
    'Xe buýt':  'bar-bus',
    'Xe tải':   'bar-truck',
};

function updateClassification(byClass) {
    const container = elements.classificationBars;
    if (!byClass || Object.keys(byClass).length === 0) {
        container.innerHTML = '<p class="no-data">Chưa có dữ liệu...</p>';
        return;
    }

    const total = Object.values(byClass).reduce((a, b) => a + b, 0);
    if (total === 0) return;

    let html = '';
    for (const [name, count] of Object.entries(byClass)) {
        const pct = Math.round((count / total) * 100);
        const colorClass = classColors[name] || 'bar-car';
        html += `
            <div class="classification-bar">
                <span class="bar-label">${name}</span>
                <div class="bar-track">
                    <div class="bar-fill ${colorClass}" style="width: ${Math.max(pct, 5)}%">${pct}%</div>
                </div>
                <span class="bar-count">${count}</span>
            </div>
        `;
    }
    container.innerHTML = html;
}

function updateDirectionStats(classDown, classUp) {
    if (classDown && Object.keys(classDown).length > 0) {
        elements.classDown.innerHTML = Object.entries(classDown)
            .map(([k, v]) => `${k}: <strong>${v}</strong>`).join('<br>');
    }
    if (classUp && Object.keys(classUp).length > 0) {
        elements.classUp.innerHTML = Object.entries(classUp)
            .map(([k, v]) => `${k}: <strong>${v}</strong>`).join('<br>');
    }
}

// ─── Events Table ──────────────────────────────────────
function updateEvents(events) {
    if (!events || events.length === 0) return;

    let html = '';
    events.slice(0, 30).forEach((ev, idx) => {
        let speedClass = 'speed-normal';
        if (ev.speed >= 80) speedClass = 'speed-danger';
        else if (ev.speed >= 60) speedClass = 'speed-warning';

        html += `
            <tr class="${idx === 0 ? 'new-event' : ''}">
                <td>${ev.time}</td>
                <td>#${ev.track_id}</td>
                <td>${ev.class}</td>
                <td>${ev.direction}</td>
                <td><span class="speed-tag ${speedClass}">${ev.speed} km/h</span></td>
            </tr>
        `;
    });
    elements.eventsBody.innerHTML = html;
}

// ─── Animate Number Change ─────────────────────────────
function animateValue(element, newValue) {
    const current = parseInt(element.textContent) || 0;
    if (current === newValue) return;

    element.textContent = newValue;
    element.style.transform = 'scale(1.15)';
    element.style.transition = 'transform 0.2s ease';
    setTimeout(() => {
        element.style.transform = 'scale(1)';
    }, 200);
}

// ─── Update Dashboard ──────────────────────────────────
function updateDashboard(data) {
    // Summary cards
    animateValue(elements.totalCount, data.total_count);
    animateValue(elements.countDown, data.count_down);
    animateValue(elements.countUp, data.count_up);
    animateValue(elements.activeTracking, data.active_tracking);

    // Speed stats
    elements.avgSpeed.textContent = data.avg_speed || 0;
    elements.maxSpeed.textContent = data.max_speed || 0;
    elements.violations.textContent = data.violations || 0;

    // FPS
    elements.fpsBadge.textContent = (data.fps || 0) + ' FPS';

    // Footer
    if (data.last_updated) {
        const d = new Date(data.last_updated);
        elements.lastUpdated.textContent = d.toLocaleTimeString('vi-VN');
    }
    elements.frameCount.textContent = data.frame_count || 0;

    // Classification
    updateClassification(data.by_class);
    updateDirectionStats(data.by_class_down, data.by_class_up);

    // Events table
    updateEvents(data.recent_events);

    // Speed chart
    if (data.speed_history && data.speed_history.length > 0) {
        // Take last N points for chart
        const newPoints = data.speed_history.slice(-MAX_CHART_POINTS);
        speedHistory.length = 0;
        speedHistory.push(...newPoints);
        drawSpeedChart();
    }
}

// ─── SSE Connection ────────────────────────────────────
function connectSSE() {
    const evtSource = new EventSource('/api/stream');

    evtSource.onmessage = function(event) {
        try {
            const data = JSON.parse(event.data);
            updateDashboard(data);
        } catch (e) {
            console.error('Lỗi parse SSE data:', e);
        }
    };

    evtSource.onerror = function() {
        console.warn('SSE mất kết nối, thử lại sau 3 giây...');
        evtSource.close();
        setTimeout(connectSSE, 3000);
    };
}

// ─── Fallback Polling ──────────────────────────────────
async function pollData() {
    try {
        const res = await fetch('/api/data');
        const data = await res.json();
        updateDashboard(data);
    } catch (e) {
        console.warn('Poll lỗi:', e);
    }
}

// ─── HLS Video Player ─────────────────────────────────
let _hlsRetryCount = 0;
const _hlsMaxRetries = 15;

function initVideoPlayer() {
    const video = document.getElementById('videoFeed');

    fetch('/api/hls_status')
        .then(res => res.json())
        .then(data => {
            if (data.hls_available) {
                startHLSPlayer(video);
            } else {
                _hlsRetryCount++;
                if (_hlsRetryCount < _hlsMaxRetries) {
                    console.log(`[HLS] Đang chờ stream... (${_hlsRetryCount}/${_hlsMaxRetries})`);
                    setTimeout(initVideoPlayer, 2000);
                } else {
                    console.warn('[HLS] Timeout, chuyển sang MJPEG');
                    fallbackToMJPEG(video);
                }
            }
        })
        .catch(() => {
            fallbackToMJPEG(video);
        });
}

function startHLSPlayer(video) {
    const hlsUrl = '/hls/stream.m3u8';

    if (typeof Hls !== 'undefined' && Hls.isSupported()) {
        const hls = new Hls({
            enableWorker: true,
            lowLatencyMode: true,
            liveSyncDurationCount: 2,
            liveMaxLatencyDurationCount: 4,
            liveDurationInfinity: true,
            highBufferWatchdogPeriod: 1,
        });

        hls.loadSource(hlsUrl);
        hls.attachMedia(video);

        hls.on(Hls.Events.MANIFEST_PARSED, () => {
            video.play().catch(() => {});
            console.log('[HLS] ✓ Phát video H.264 qua HLS');
        });

        hls.on(Hls.Events.ERROR, (event, data) => {
            if (data.fatal) {
                switch (data.type) {
                    case Hls.ErrorTypes.NETWORK_ERROR:
                        console.warn('[HLS] Lỗi mạng, thử lại...');
                        setTimeout(() => hls.startLoad(), 1000);
                        break;
                    case Hls.ErrorTypes.MEDIA_ERROR:
                        console.warn('[HLS] Lỗi media, recovering...');
                        hls.recoverMediaError();
                        break;
                    default:
                        console.error('[HLS] Lỗi fatal, chuyển MJPEG');
                        hls.destroy();
                        fallbackToMJPEG(video);
                        break;
                }
            }
        });
    } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
        // Safari native HLS support
        video.src = hlsUrl;
        video.addEventListener('loadedmetadata', () => {
            video.play().catch(() => {});
        });
    } else {
        fallbackToMJPEG(video);
    }
}

function fallbackToMJPEG(videoEl) {
    console.warn('[Video] Chuyển sang MJPEG fallback');
    const img = document.createElement('img');
    img.id = 'videoFeed';
    img.src = '/video_feed';
    img.alt = 'Video giám sát trực tiếp (MJPEG)';
    videoEl.parentNode.replaceChild(img, videoEl);
}

// ─── Init ──────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    // Khởi tạo video player (HLS → MJPEG fallback)
    initVideoPlayer();

    // Try SSE first, fallback to polling
    if (typeof EventSource !== 'undefined') {
        connectSSE();
    } else {
        setInterval(pollData, 2000);
    }

    // Resize chart on window resize
    window.addEventListener('resize', drawSpeedChart);

    // Initial chart draw
    drawSpeedChart();
});
