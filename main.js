document.addEventListener('DOMContentLoaded', () => {

    // --- Smart OS Detection for Hero Button & Platform Cards ---
    const ua = navigator.userAgent || '';
    const isAndroid = /Android/i.test(ua);
    const isMac = /Macintosh|Mac OS X/i.test(ua) && !/iPhone|iPad|iPod/i.test(ua);
    const isWindows = /Windows/i.test(ua);

    const heroSmartBtn = document.getElementById('hero-smart-btn');
    if (heroSmartBtn) {
        if (isAndroid) {
            heroSmartBtn.href = 'downloads/Tawbah_v1.4.0.apk';
            heroSmartBtn.innerHTML = '<span class="icon">📱</span> تحميل مباشر للأندرويد (v1.4.0)';
            heroSmartBtn.classList.add('track-download');
        } else if (isMac) {
            heroSmartBtn.href = 'downloads/Tawbah_macOS_v1.4.0.dmg?b=3';
            heroSmartBtn.innerHTML = '<span class="icon">🍎</span> تحميل مباشر لنظام الماك (DMG)';
            heroSmartBtn.classList.add('track-download');
        } else if (isWindows) {
            heroSmartBtn.href = 'downloads/Tawbah_Setup_v1.4.0.exe';
            heroSmartBtn.innerHTML = '<span class="icon">💻</span> تحميل مباشر للويندوز (v1.4.0)';
            heroSmartBtn.classList.add('track-download');
        }
    }

    const detectedOsKey = isAndroid ? 'android' : (isMac ? 'mac' : (isWindows ? 'windows' : ''));
    if (detectedOsKey) {
        const activeCard = document.querySelector(`.platform-card[data-os="${detectedOsKey}"]`);
        if (activeCard) {
            activeCard.classList.add('recommended-os');
        }
    }

    // --- Fetch Download Count (GitHub + Web Clicks) ---
    async function setDownloadCount() {
        const downloadCounter = document.getElementById('github-downloads');
        if (!downloadCounter) return;
        
        try {
            let githubTotal = 0;
            try {
                const response = await fetch('https://api.github.com/repos/saeedali33/Tawbah/releases');
                if(response.ok) {
                    const releases = await response.json();
                    releases.forEach(r => {
                        r.assets.forEach(a => {
                            githubTotal += a.download_count;
                        });
                    });
                }
            } catch(e) { console.error('GitHub fetch failed:', e); }

            let webClicks = 0;
            try {
                const counterRes = await fetch('https://api.counterapi.dev/v1/tawbah_app_saeed/downloads');
                if(counterRes.ok) {
                    const data = await counterRes.json();
                    webClicks = data.count || 0;
                }
            } catch(e) { console.error('CounterAPI fetch failed:', e); }

            let total = githubTotal + webClicks;
            downloadCounter.setAttribute('data-target', total);
            
            if (downloadCounter.innerText !== '0') {
                const inc = total / 200;
                let count = 0;
                const animate = () => {
                    if (count < total) {
                        count += inc;
                        downloadCounter.innerText = Math.ceil(count);
                        setTimeout(animate, 20);
                    } else {
                        downloadCounter.innerText = "+" + total.toLocaleString();
                    }
                };
                animate();
            }
        } catch(e) {
            console.error(e);
        }
    }
    setDownloadCount();
    
    // --- Visual and Persistent Click Tracker for All 3 Platform Download Buttons ---
    const downloadBtns = document.querySelectorAll('.track-download, a[href*="downloads/"], a[href*="releases/download"]');
    downloadBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const counter = document.getElementById('github-downloads');
            
            fetch('https://api.counterapi.dev/v1/tawbah_app_saeed/downloads/up')
               .catch(err => console.error('Failed to update counter:', err));

            if (counter && !btn.hasAttribute('data-clicked')) {
                btn.setAttribute('data-clicked', 'true');
                
                let currentVal = parseInt(counter.getAttribute('data-target')) || parseInt(counter.innerText.replace(/\D/g, '')) || 0;
                let newVal = currentVal + 1;
                
                counter.innerText = "+" + newVal.toLocaleString();
                counter.setAttribute('data-target', newVal);
            }
        });
    });

    // --- Sticky Header Effect ---
    const header = document.querySelector('.header');
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            header.classList.add('scrolled');
        } else {
            header.classList.remove('scrolled');
        }
    });

    // --- Mobile Menu Toggle ---
    const menuBtn = document.querySelector('.mobile-menu-btn');
    const navbar = document.querySelector('.navbar');
    
    if (menuBtn) {
        menuBtn.addEventListener('click', () => {
            navbar.classList.toggle('active');
        });
    }

    // --- Copy functionality for InstaPay ---
    const copyBtns = document.querySelectorAll('.copy-btn');
    const toast = document.getElementById('toast');

    copyBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            const card = e.target.closest('.donate-card');
            const number = card.getAttribute('data-clipboard');
            
            if (number) {
                navigator.clipboard.writeText(number).then(() => {
                    showToast();
                }).catch(() => {
                    const tempInput = document.createElement('input');
                    tempInput.value = number;
                    document.body.appendChild(tempInput);
                    tempInput.select();
                    document.execCommand('copy');
                    document.body.removeChild(tempInput);
                    showToast();
                });
            }
        });
    });

    function showToast() {
        toast.classList.add('show');
        setTimeout(() => {
            toast.classList.remove('show');
        }, 3000);
    }

    // --- Scroll Animations via Intersection Observer ---
    const animatedElements = document.querySelectorAll('.fade-in-up, .fade-in-left, .fade-in-right, .stagger-in');

    const observerOptions = {
        root: null,
        rootMargin: '0px',
        threshold: 0.15
    };

    const scrollObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                
                if(entry.target.classList.contains('stagger-in')) {
                    const children = entry.target.children;
                    for(let i=0; i<children.length; i++) {
                        children[i].style.transitionDelay = `${i * 150}ms`;
                        children[i].classList.add('is-visible');
                    }
                }
                
                if (entry.target.classList.contains('stats') || entry.target.querySelector('.counter')) {
                   startCounters(entry.target);
                }
                
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    animatedElements.forEach(el => {
        scrollObserver.observe(el);
    });

    // --- Animated Counters ---
    let countersStarted = false;
    
    function startCounters(container) {
        const counters = container.querySelectorAll('.counter');
        if (countersStarted || counters.length === 0) return;
        
        countersStarted = true;
        const speed = 200;

        counters.forEach(counter => {
            const animate = () => {
                const target = +counter.getAttribute('data-target');
                const count = +counter.innerText.replace(/\+/g, '');
                const inc = target / speed;

                if (count < target) {
                    counter.innerText = Math.ceil(count + inc);
                    setTimeout(animate, 20);
                } else {
                    counter.innerText = "+" + target.toLocaleString();
                }
            };
            animate();
        });
    }

    // Smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            const targetId = this.getAttribute('href');
            if (!targetId || !targetId.startsWith('#')) return;
            e.preventDefault();
            if (targetId === '#') return;
            
            const targetElement = document.querySelector(targetId);
            if (targetElement) {
                navbar.classList.remove('active');
                const headerOffset = 80;
                const elementPosition = targetElement.getBoundingClientRect().top;
                const offsetPosition = elementPosition + window.pageYOffset - headerOffset;
  
                window.scrollTo({
                     top: offsetPosition,
                     behavior: "smooth"
                });
            }
        });
    });

});
