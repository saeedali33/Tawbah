/**
 * Tawbah Official Website Frontend Engine v2.0
 * - Dark/Light Sanctuary theme persistence
 * - Smart OS detection & direct download routing
 * - Interactive Hero Tasbih & live prayer countdown
 * - WAI-ARIA keyboard-accessible system walkthrough tabs
 * - Real Cloudflare Worker + D1 telemetry with GitHub Releases baseline fallback
 */

document.addEventListener('DOMContentLoaded', () => {
    const cfg = window.TAWBAH_CONFIG || { apiBaseUrl: '', version: '1.4.0', githubRepo: 'saeedali33/Tawbah' };
    const apiBase = String(cfg.apiBaseUrl || '').replace(/\/+$/, '');

    // =========================================================================
    // 1. Dark / Light Theme Switcher
    // =========================================================================
    const themeBtn = document.getElementById('theme-toggle');
    const metaTheme = document.querySelector('meta[name="theme-color"]');

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        if (metaTheme) {
            metaTheme.setAttribute('content', theme === 'light' ? '#F7F3EB' : '#051310');
        }
        try {
            localStorage.setItem('tawbah_web_theme', theme);
        } catch (e) { }
    }

    if (themeBtn) {
        themeBtn.addEventListener('click', () => {
            const current = document.documentElement.getAttribute('data-theme') || 'dark';
            applyTheme(current === 'dark' ? 'light' : 'dark');
        });
    }

    // =========================================================================
    // 2. Smart OS Detection for Hero CTA & Download Cards
    // =========================================================================
    const ua = navigator.userAgent || '';
    const isAndroid = /Android/i.test(ua);
    const isMac = /Macintosh|Mac OS X/i.test(ua) && !/iPhone|iPad|iPod/i.test(ua);
    const isWindows = /Windows/i.test(ua);

    const heroSmartBtn = document.getElementById('hero-smart-btn');
    if (heroSmartBtn) {
        if (isAndroid) {
            heroSmartBtn.href = 'downloads/Tawbah_v1.4.0.apk';
            heroSmartBtn.setAttribute('data-platform', 'android');
            heroSmartBtn.setAttribute('download', '');
            heroSmartBtn.classList.add('track-download');
            heroSmartBtn.querySelector('span').textContent = 'تحميل مباشر للأندرويد • APK';
        } else if (isMac) {
            heroSmartBtn.href = 'downloads/Tawbah_macOS_v1.4.0.dmg?b=3';
            heroSmartBtn.setAttribute('data-platform', 'macos');
            heroSmartBtn.setAttribute('download', '');
            heroSmartBtn.classList.add('track-download');
            heroSmartBtn.querySelector('span').textContent = 'تحميل مباشر لنظام الماك • DMG';
        } else if (isWindows) {
            heroSmartBtn.href = 'downloads/Tawbah_Setup_v1.4.0.exe?b=2';
            heroSmartBtn.setAttribute('data-platform', 'windows');
            heroSmartBtn.setAttribute('download', '');
            heroSmartBtn.classList.add('track-download');
            heroSmartBtn.querySelector('span').textContent = 'تحميل مباشر للويندوز • EXE';
        }
    }

    const detectedKey = isAndroid ? 'android' : (isMac ? 'mac' : (isWindows ? 'windows' : ''));
    if (detectedKey) {
        const card = document.querySelector(`.platform-card[data-os="${detectedKey}"]`);
        const badge = document.getElementById(`badge-${detectedKey}`);
        if (card) card.classList.add('recommended-os');
        if (badge) badge.textContent = 'النسخة المتوافقة مع جهازك الحالي';
    }

    // =========================================================================
    // 3. Interactive Hero Live Countdown & Tasbih Widget
    // =========================================================================
    const liveTimerEl = document.getElementById('mockup-live-timer');
    let remainingSec = 42 * 60 + 18;
    if (liveTimerEl) {
        setInterval(() => {
            remainingSec = remainingSec > 0 ? remainingSec - 1 : 45 * 60;
            const h = String(Math.floor(remainingSec / 3600)).padStart(2, '0');
            const m = String(Math.floor((remainingSec % 3600) / 60)).padStart(2, '0');
            const s = String(remainingSec % 60).padStart(2, '0');
            liveTimerEl.textContent = `${h}:${m}:${s}`;
        }, 1000);
    }

    const tasbihBtn = document.getElementById('hero-tasbih-btn');
    const tasbihCountEl = document.getElementById('hero-tasbih-count');
    const tasbihPhraseEl = document.getElementById('hero-tasbih-phrase');
    const dhikrList = [
        'سبحان الله وبحمده',
        'الحمد لله رب العالمين',
        'لا إله إلا الله',
        'الله أكبر كبيراً',
        'أستغفر الله وأتوب إليه'
    ];
    let tasbihCount = 0;
    let dhikrIdx = 0;

    if (tasbihBtn && tasbihCountEl && tasbihPhraseEl) {
        tasbihBtn.addEventListener('click', () => {
            tasbihCount += 1;
            tasbihCountEl.textContent = String(tasbihCount);
            if (tasbihCount % 33 === 0) {
                dhikrIdx = (dhikrIdx + 1) % dhikrList.length;
                tasbihPhraseEl.textContent = dhikrList[dhikrIdx];
            }
        });
    }

    // =========================================================================
    // 4. Accessible Walkthrough Tabs (Click + Arrow Keys)
    // =========================================================================
    const tabs = Array.from(document.querySelectorAll('.wt-tab'));
    const panels = Array.from(document.querySelectorAll('.wt-panel'));

    function activateTab(targetTab, moveFocus = false) {
        const key = targetTab.getAttribute('data-tab');
        tabs.forEach(t => {
            const selected = t === targetTab;
            t.classList.toggle('active', selected);
            t.setAttribute('aria-selected', selected ? 'true' : 'false');
            t.setAttribute('tabindex', selected ? '0' : '-1');
        });
        panels.forEach(p => {
            const match = p.id === `panel-${key}`;
            p.classList.toggle('active', match);
            if (match) p.removeAttribute('hidden');
            else p.setAttribute('hidden', '');
        });
        if (moveFocus) targetTab.focus();
    }

    tabs.forEach((tab, idx) => {
        tab.addEventListener('click', () => activateTab(tab, false));
        tab.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown' || e.key === 'ArrowLeft') {
                e.preventDefault();
                activateTab(tabs[(idx + 1) % tabs.length], true);
            } else if (e.key === 'ArrowUp' || e.key === 'ArrowRight') {
                e.preventDefault();
                activateTab(tabs[(idx - 1 + tabs.length) % tabs.length], true);
            }
        });
    });

    // =========================================================================
    // 5. Header Scroll, Mobile Drawer & InstaPay Copy
    // =========================================================================
    const header = document.getElementById('site-header');
    window.addEventListener('scroll', () => {
        if (header) header.classList.toggle('scrolled', window.scrollY > 36);
    }, { passive: true });

    const menuBtn = document.getElementById('mobile-menu-btn');
    const navbar = document.getElementById('main-nav');
    if (menuBtn && navbar) {
        menuBtn.addEventListener('click', () => {
            const open = navbar.classList.toggle('active');
            menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && navbar.classList.contains('active')) {
                navbar.classList.remove('active');
                menuBtn.setAttribute('aria-expanded', 'false');
            }
        });
        navbar.querySelectorAll('a').forEach(link => {
            link.addEventListener('click', () => {
                navbar.classList.remove('active');
                menuBtn.setAttribute('aria-expanded', 'false');
            });
        });
    }

    const toast = document.getElementById('toast');
    function showToast(msg) {
        if (!toast) return;
        toast.textContent = msg;
        toast.classList.add('show');
        setTimeout(() => toast.classList.remove('show'), 2800);
    }

    document.querySelectorAll('.copy-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const card = btn.closest('[data-clipboard]');
            const num = card ? card.getAttribute('data-clipboard') : '';
            if (!num) return;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(num).then(() => showToast('تم نسخ رقم إنستاباي بنجاح ✓'));
            }
            sendTelemetryEvent({ type: 'cta', target: 'instapay' });
        });
    });

    document.querySelectorAll('.track-cta').forEach(el => {
        el.addEventListener('click', () => {
            const target = el.getAttribute('data-cta');
            if (target) sendTelemetryEvent({ type: 'cta', target });
        });
    });

    // =========================================================================
    // 6. Real Cloudflare + D1 Analytics & Genuine Counter Rendering
    // =========================================================================
    const dlEl = document.getElementById('stat-total-downloads');
    const visEl = document.getElementById('stat-unique-visitors');
    const activeEl = document.getElementById('stat-active-now');
    const splitEl = document.getElementById('stat-platforms-split');

    function animateNumber(el, targetValue, prefix = '') {
        if (!el) return;
        const target = Math.max(0, Number(targetValue) || 0);
        el.dataset.rawValue = String(target);
        const duration = 900;
        const start = performance.now();
        function frame(now) {
            const progress = Math.min(1, (now - start) / duration);
            const eased = 1 - Math.pow(1 - progress, 3);
            const val = Math.round(target * eased);
            el.textContent = prefix + val.toLocaleString('en-US');
            if (progress < 1) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
    }

    function sendTelemetryEvent(payload) {
        if (!apiBase) return;
        const params = new URLSearchParams(window.location.search);
        const body = JSON.stringify({
            ...payload,
            version: cfg.version || '1.4.0',
            referrer: document.referrer || '',
            utmSource: params.get('utm_source') || '',
            path: window.location.pathname
        });
        try {
            fetch(`${apiBase}/api/v1/events`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body,
                keepalive: true
            }).catch(() => { });
        } catch (e) { }
    }

    async function loadGenuineStats() {
        // 1. Primary path: Live Cloudflare Worker + D1 SQL API
        if (apiBase) {
            try {
                sendTelemetryEvent({ type: 'pageview' });
                const res = await fetch(`${apiBase}/api/v1/stats/public`);
                if (res.ok) {
                    const data = await res.json();
                    const dls = data.downloads || {};
                    animateNumber(dlEl, dls.total || 0, '+');
                    animateNumber(visEl, Math.max(1, data.uniqueVisitors || 1), '+');
                    if (activeEl) {
                        const active = Math.max(1, Number(data.activeNow || 1));
                        activeEl.textContent = `${active} متصل الآن`;
                    }
                    if (splitEl) {
                        splitEl.textContent = `أندرويد: ${dls.android || 0} • ويندوز: ${dls.windows || 0} • ماك: ${dls.macos || 0}`;
                    }
                    return;
                }
            } catch (e) { }
        }

        // 2. Clean fallback: Direct GitHub Releases real asset download counts
        try {
            const ghRes = await fetch(`https://api.github.com/repos/${cfg.githubRepo}/releases`);
            if (ghRes.ok) {
                const releases = await ghRes.json();
                let android = 0, windows = 0, macos = 0;
                releases.forEach(r => {
                    (r.assets || []).forEach(a => {
                        const n = String(a.name || '').toLowerCase();
                        const c = Number(a.download_count || 0);
                        if (n.endsWith('.apk')) android += c;
                        else if (n.endsWith('.exe')) windows += c;
                        else if (n.endsWith('.dmg') || n.endsWith('.zip')) macos += c;
                    });
                });
                const total = android + windows + macos;
                animateNumber(dlEl, total, '+');
                if (visEl) visEl.textContent = 'مباشر';
                if (splitEl) {
                    splitEl.textContent = `أندرويد: ${android} • ويندوز: ${windows} • ماك: ${macos}`;
                }
            }
        } catch (e) {
            if (dlEl) dlEl.textContent = 'متاح';
            if (visEl) visEl.textContent = 'نشط';
        }
    }

    loadGenuineStats();

    // Heartbeat every 60s while tab is visible to keep "متصل الآن" accurate
    if (apiBase) {
        setInterval(() => {
            if (document.visibilityState === 'visible') {
                sendTelemetryEvent({ type: 'heartbeat' });
            }
        }, 60000);
    }

    // Track real downloads per platform with idempotent session key
    document.querySelectorAll('.track-download').forEach(link => {
        link.addEventListener('click', () => {
            const platform = link.getAttribute('data-platform') || '';
            if (platform) {
                const bucket = Math.floor(Date.now() / 600000);
                sendTelemetryEvent({
                    type: 'download',
                    platform,
                    idempotencyKey: `${platform}-${bucket}`
                });
            }
            if (dlEl && !link.dataset.countedOnce) {
                link.dataset.countedOnce = '1';
                const cur = Number(dlEl.dataset.rawValue || 0) + 1;
                dlEl.dataset.rawValue = String(cur);
                dlEl.textContent = '+' + cur.toLocaleString('en-US');
            }
        });
    });

    // =========================================================================
    // 7. IntersectionObserver Scroll Reveal
    // =========================================================================
    const revealEls = document.querySelectorAll('.fade-in-up, .stagger-in');
    if ('IntersectionObserver' in window) {
        const obs = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-visible');
                    obs.unobserve(entry.target);
                }
            });
        }, { threshold: 0.12 });
        revealEls.forEach(el => obs.observe(el));
    } else {
        revealEls.forEach(el => el.classList.add('is-visible'));
    }
});
