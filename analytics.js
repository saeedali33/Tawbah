/**
 * Tawbah Protected Owner Analytics Dashboard Controller
 */

document.addEventListener('DOMContentLoaded', () => {
    const cfg = window.TAWBAH_CONFIG || { apiBaseUrl: '' };
    const authSection = document.getElementById('auth-section');
    const dashSection = document.getElementById('dashboard-section');
    const authForm = document.getElementById('auth-form');
    const apiUrlInput = document.getElementById('api-url-input');
    const apiUrlGroup = document.getElementById('api-url-group');
    const tokenInput = document.getElementById('admin-token-input');
    const errorBanner = document.getElementById('auth-error');
    const logoutBtn = document.getElementById('logout-btn');
    const refreshBtn = document.getElementById('refresh-btn');
    const loginBtn = document.getElementById('login-submit-btn');

    let currentDays = 30;
    const regionNames = typeof Intl !== 'undefined' && Intl.DisplayNames
        ? new Intl.DisplayNames(['ar'], { type: 'region' })
        : null;

    function countryLabel(code) {
        const c = String(code || '').toUpperCase();
        if (!c || c === 'UN' || c === 'XX') return 'غير محدد';
        try {
            return (regionNames && regionNames.of(c)) || c;
        } catch {
            return c;
        }
    }

    function platformArabic(p) {
        const s = String(p || '').toLowerCase();
        if (s === 'android') return 'أندرويد (APK)';
        if (s === 'windows') return 'ويندوز (EXE)';
        if (s === 'macos') return 'ماك (DMG)';
        return p;
    }

    const savedUrl = localStorage.getItem('tawbah_admin_api_url') || cfg.apiBaseUrl || '';
    const savedToken = sessionStorage.getItem('tawbah_admin_token') || '';
    if (apiUrlInput) apiUrlInput.value = savedUrl;
    if (cfg.apiBaseUrl && apiUrlGroup) {
        apiUrlGroup.style.display = 'none';
    }

    function showError(msg) {
        if (!errorBanner) return;
        errorBanner.textContent = msg;
        errorBanner.hidden = false;
    }

    function escapeHtml(s) {
        return String(s ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function renderBarList(containerId, items, labelFn) {
        const el = document.getElementById(containerId);
        if (!el) return;
        el.innerHTML = '';
        if (!items || items.length === 0) {
            el.innerHTML = '<small class="telemetry-sub">لا توجد بيانات مسجلة في هذه الفترة بعد.</small>';
            return;
        }
        const maxVal = Math.max(1, ...items.map(i => Number(i.value) || 0));
        items.forEach(item => {
            const val = Number(item.value) || 0;
            const pct = Math.max(4, Math.round((val / maxVal) * 100));
            const rawLbl = labelFn ? labelFn(item.label) : item.label;
            const row = document.createElement('div');
            row.innerHTML = `
                <div class="bar-row-top">
                    <span>${escapeHtml(rawLbl)}</span>
                    <span>${val.toLocaleString('en-US')}</span>
                </div>
                <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
            `;
            el.appendChild(row);
        });
    }

    function renderDailyChart(series) {
        const chart = document.getElementById('daily-visitors-chart');
        if (!chart) return;
        chart.innerHTML = '';
        if (!series || series.length === 0) {
            chart.innerHTML = '<small class="telemetry-sub">ستظهر الأعمدة اليومية مع أول زيارة مسجلة.</small>';
            return;
        }
        const maxU = Math.max(1, ...series.map(d => Number(d.unique_visitors) || 0));
        series.forEach(d => {
            const u = Number(d.unique_visitors) || 0;
            const v = Number(d.page_views) || 0;
            const pct = Math.max(4, Math.round((u / maxU) * 145));
            const col = document.createElement('div');
            col.className = 'day-col';
            col.title = `${d.day}: ${u} زائر فريد (${v} مشاهدة)`;
            col.innerHTML = `
                <div class="day-bar" style="height:${pct}px"></div>
                <span class="day-lbl">${String(d.day || '').slice(5)}</span>
            `;
            chart.appendChild(col);
        });
    }

    function renderRecentDownloads(rows) {
        const tbody = document.getElementById('recent-downloads-tbody');
        if (!tbody) return;
        tbody.innerHTML = '';
        if (!rows || rows.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">لا توجد عمليات تحميل مسجلة من الموقع بعد.</td></tr>';
            return;
        }
        rows.forEach(r => {
            const dt = new Date(Number(r.created_at || 0) * 1000);
            const timeStr = dt.toLocaleString('ar-EG', { dateStyle: 'short', timeStyle: 'short' });
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${escapeHtml(timeStr)}</td>
                <td><strong>${escapeHtml(platformArabic(r.platform))}</strong></td>
                <td>${escapeHtml(r.os || '—')}</td>
                <td>${escapeHtml(countryLabel(r.country))}</td>
                <td>${escapeHtml(r.referrer || 'Direct')}</td>
            `;
            tbody.appendChild(tr);
        });
    }

    async function fetchAdminDashboard(apiBase, token) {
        const cleanBase = String(apiBase || '').trim().replace(/\/+$/, '');
        if (!cleanBase) {
            showError('يرجى إدخال رابط خادم Cloudflare Worker أولاً.');
            return false;
        }
        loginBtn.disabled = true;
        loginBtn.textContent = 'جاري التحقق والتحميل...';
        errorBanner.hidden = true;

        try {
            const res = await fetch(`${cleanBase}/api/v1/stats/admin?days=${currentDays}`, {
                headers: { Authorization: `Bearer ${token}` }
            });
            if (res.status === 401 || res.status === 403) {
                showError('رمز الإدارة السري غير صحيح. تأكد من كتابته بدقة.');
                return false;
            }
            if (!res.ok) {
                showError(`تعذر جلب البيانات من الخادم (رمز الحالة: ${res.status}).`);
                return false;
            }
            const data = await res.json();
            const k = data.kpis || {};
            const p = k.downloadsByPlatform || {};
            const ctas = k.ctaClicks || {};

            localStorage.setItem('tawbah_admin_api_url', cleanBase);
            sessionStorage.setItem('tawbah_admin_token', token);

            authSection.hidden = true;
            dashSection.hidden = false;
            logoutBtn.hidden = false;

            document.getElementById('last-updated-label').textContent =
                `آخر تحديث مباشر: ${new Date().toLocaleTimeString('ar-EG')} • نطاق العرض: آخر ${currentDays} يوماً`;

            document.getElementById('kpi-active').textContent = Number(k.activeNow || 0).toLocaleString('en-US');
            document.getElementById('kpi-today-uniques').textContent = Number(k.todayUniques || 0).toLocaleString('en-US');
            document.getElementById('kpi-today-views').textContent = `مشاهدات اليوم: ${Number(k.todayViews || 0).toLocaleString('en-US')}`;
            document.getElementById('kpi-total-uniques').textContent = Number(k.totalUniques || 0).toLocaleString('en-US');
            document.getElementById('kpi-total-views').textContent = `إجمالي المشاهدات: ${Number(k.totalViews || 0).toLocaleString('en-US')}`;
            document.getElementById('kpi-total-downloads').textContent = Number(k.totalDownloads || 0).toLocaleString('en-US');
            document.getElementById('kpi-today-downloads').textContent = `تحميلات اليوم: ${Number(k.todayDownloads || 0).toLocaleString('en-US')}`;

            renderDailyChart(data.dailySeries || []);

            renderBarList('platform-downloads-list', [
                { label: 'ويندوز (EXE)', value: p.windows || 0 },
                { label: 'أندرويد (APK)', value: p.android || 0 },
                { label: 'ماك (DMG)', value: p.macos || 0 }
            ]);

            renderBarList(
                'countries-list',
                (data.countries || []).map(c => ({ label: c.country, value: c.visitors })),
                countryLabel
            );

            renderBarList(
                'os-list',
                (data.operatingSystems || []).map(o => ({ label: o.os, value: o.visitors }))
            );

            const refItems = (data.referrers || []).map(r => ({ label: r.referrer, value: r.visitors }));
            refItems.push(
                { label: 'نسخ رقم InstaPay', value: ctas.instapay || 0 },
                { label: 'الضغط على قناة تليجرام', value: ctas.telegram || 0 },
                { label: 'الضغط على PayPal', value: ctas.paypal || 0 }
            );
            renderBarList('referrers-list', refItems.filter(x => x.value > 0));

            renderRecentDownloads(data.recentDownloads || []);
            return true;
        } catch (e) {
            showError('تعذر الاتصال بخادم التحليلات. تأكد من تفعيل خادم Cloudflare Worker واتصالك بالإنترنت.');
            return false;
        } finally {
            loginBtn.disabled = false;
            loginBtn.textContent = 'فتح لوحة التحليلات';
        }
    }

    authForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const urlVal = cfg.apiBaseUrl || apiUrlInput.value;
        fetchAdminDashboard(urlVal, tokenInput.value.trim());
    });

    if (savedUrl && savedToken) {
        tokenInput.value = savedToken;
        fetchAdminDashboard(savedUrl, savedToken);
    }

    refreshBtn.addEventListener('click', () => {
        const urlVal = cfg.apiBaseUrl || localStorage.getItem('tawbah_admin_api_url') || apiUrlInput.value;
        const tok = sessionStorage.getItem('tawbah_admin_token') || tokenInput.value.trim();
        fetchAdminDashboard(urlVal, tok);
    });

    document.querySelectorAll('.range-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.range-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentDays = Number(btn.getAttribute('data-days') || 30);
            const urlVal = cfg.apiBaseUrl || localStorage.getItem('tawbah_admin_api_url') || apiUrlInput.value;
            const tok = sessionStorage.getItem('tawbah_admin_token') || tokenInput.value.trim();
            fetchAdminDashboard(urlVal, tok);
        });
    });

    logoutBtn.addEventListener('click', () => {
        sessionStorage.removeItem('tawbah_admin_token');
        tokenInput.value = '';
        dashSection.hidden = true;
        logoutBtn.hidden = true;
        authSection.hidden = false;
    });
});
