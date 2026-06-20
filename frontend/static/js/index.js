// State Management
let currentUser = null;
let authToken = localStorage.getItem('taxease_token') || null;
let sessionId = localStorage.getItem('taxease_session_id') || null;
let currentLanguage = localStorage.getItem('taxease_lang') || 'en';

// Initialize Session ID for guests if not set
let paymentChartInstance = null;
if (!sessionId) {
    sessionId = 'sess_' + Math.random().toString(36).substr(2, 9) + Date.now().toString(36);
    localStorage.setItem('taxease_session_id', sessionId);
}

// Safe Lucide Icons Creator helper
function safeCreateIcons() {
    if (typeof lucide !== 'undefined' && lucide.createIcons) {
        lucide.createIcons();
    }
}

// UI Elements
const searchForm = document.getElementById('property-search-form');
const searchInput = document.getElementById('search-input');
const searchResults = document.getElementById('search-results');

const calcForm = document.getElementById('tax-calculator-form');
const calcAreaInput = document.getElementById('calc-area');
const calcAreaVal = document.getElementById('calc-area-val');
const calcYearInput = document.getElementById('calc-year');
const calcYearVal = document.getElementById('calc-year-val');
const calcTypeSelect = document.getElementById('calc-type');
const calcZoneSelect = document.getElementById('calc-zone');
const calcAmountDisplay = document.getElementById('calc-amount-display');
const calcFormulaBreakdown = document.getElementById('calc-formula-breakdown');

const chatForm = document.getElementById('chat-input-form');
const chatInput = document.getElementById('chat-input');
const chatContainer = document.getElementById('chat-messages-container');
const chatSuggestions = document.getElementById('chat-suggestions-container');
const btnSendChat = document.getElementById('btn-send-chat');

const authModal = document.getElementById('auth-modal');
const btnShowLogin = document.getElementById('btn-show-login');
const btnCloseAuthModal = document.getElementById('btn-close-auth-modal');
const toggleLoginBtn = document.getElementById('toggle-login');
const toggleRegisterBtn = document.getElementById('toggle-register');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const headerAuthSection = document.getElementById('header-auth-section');

const paymentModal = document.getElementById('payment-modal');
const btnClosePaymentModal = document.getElementById('btn-close-payment-modal');
const paymentModalBody = document.getElementById('payment-modal-body');

// Base API request wrapper
async function apiFetch(url, options = {}) {
    const headers = options.headers || {};
    headers['Content-Type'] = 'application/json';
    
    // Inject CSRF Token from Cookie
    const csrfToken = getCookie('csrftoken');
    if (csrfToken) {
        headers['X-CSRFToken'] = csrfToken;
    }
    
    // Inject Auth token if logged in
    if (authToken) {
        headers['Authorization'] = `Token ${authToken}`;
    }
    
    options.headers = headers;
    
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    
    if (!response.ok) {
        const error = new Error(data.error || data.message || 'API request failed');
        error.status = response.status;
        error.errors = data;
        throw error;
    }
    
    return data;
}

// Get Cookie helper (for CSRF)
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Parse markdown to HTML (safely)
let chatSessionState = {};

function parseMarkdown(text) {
    if (!text) return '';
    let html = text;
    
    // Safety escape HTML tags except custom markdown constructs we convert
    html = html
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
        
    function parseInlineMarkdown(txt) {
        let result = txt;
        // Bold
        result = result.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        // Italics
        result = result.replace(/\*(.*?)\*/g, '<em>$1</em>');
        // Inline code
        result = result.replace(/`(.*?)`/g, '<code>$1</code>');
        
        // Inline action buttons: [Pay Now](action:pay:PROP001)
        result = result.replace(/\[(.*?)\]\(action:(.*?):(.*?)\)/g, (match, label, action, param) => {
            const icon = action === 'pay' ? 'credit-card' : action === 'search' ? 'search' : 'arrow-right';
            return `<button class="chat-action-btn" onclick="handleChatAction('${action}', '${param}')"><i data-lucide="${icon}"></i> ${label}</button>`;
        });
        
        return result;
    }

    const lines = html.split('\n');
    let result = [];
    let inUl = false;
    let inOl = false;
    let inCodeBlock = false;
    
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        
        // Handle code blocks
        if (line.trim().startsWith('```')) {
            if (inCodeBlock) {
                result.push('</code></pre>');
                inCodeBlock = false;
            } else {
                const langMatch = line.match(/^```(\w*)/);
                const lang = langMatch ? langMatch[1] : '';
                result.push(`<pre><code class="${lang ? 'language-' + lang : ''}">`);
                inCodeBlock = true;
            }
            continue;
        }
        
        if (inCodeBlock) {
            result.push(line);
            continue;
        }
        
        // Headers
        const headerMatch = line.match(/^(###|##|#)\s+(.*)/);
        if (headerMatch) {
            if (inUl) { result.push('</ul>'); inUl = false; }
            if (inOl) { result.push('</ol>'); inOl = false; }
            const level = headerMatch[1].length;
            result.push(`<h${level}>${parseInlineMarkdown(headerMatch[2])}</h${level}>`);
            continue;
        }
        
        // Horizontal rule
        if (line.trim() === '---') {
            if (inUl) { result.push('</ul>'); inUl = false; }
            if (inOl) { result.push('</ol>'); inOl = false; }
            result.push('<hr>');
            continue;
        }
        
        // Lists
        const bulletMatch = line.match(/^\s*[-•*]\s+(.*)/);
        const numMatch = line.match(/^\s*\d+\.\s+(.*)/);
        
        if (bulletMatch) {
            if (!inUl) { result.push('<ul>'); inUl = true; }
            if (inOl) { result.push('</ol>'); inOl = false; }
            result.push(`<li>${parseInlineMarkdown(bulletMatch[1])}</li>`);
        } else if (numMatch) {
            if (!inOl) { result.push('<ol>'); inOl = true; }
            if (inUl) { result.push('</ul>'); inUl = false; }
            result.push(`<li>${parseInlineMarkdown(numMatch[1])}</li>`);
        } else {
            if (inUl) { result.push('</ul>'); inUl = false; }
            if (inOl) { result.push('</ol>'); inOl = false; }
            result.push(parseInlineMarkdown(line));
        }
    }
    
    if (inUl) result.push('</ul>');
    if (inOl) result.push('</ol>');
    
    html = result.join('\n');
    
    // Line breaks
    html = html.replace(/\n/g, '<br>');
    
    // Restore newlines inside code blocks
    html = html.replace(/<pre[\s\S]*?>([\s\S]*?)<\/pre>/g, (match) => {
        return match.replace(/<br>/g, '\n');
    });
    
    // Clean up extra br tags around block elements
    html = html.replace(/<br>\s*(<\/?(ul|ol|li|h[1-3]|hr|pre|code))/gi, '$1');
    html = html.replace(/((ul|ol|li|h[1-3]|hr|pre|code)>)\s*<br>/gi, '$1');
    
    return html;
}

// Global Chat Action Handler
async function handleChatAction(action, param) {
    if (action === 'pay') {
        const sInput = document.getElementById('search-input');
        if (sInput) {
            sInput.value = param;
        }
        if (searchForm) {
            searchResults.innerHTML = '<div style="text-align:center; padding: 20px;"><div class="typing-indicator" style="justify-content:center;"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>Retrieving invoice records...</div>';
            try {
                const properties = await apiFetch(`/api/properties/?q=${encodeURIComponent(param)}`);
                if (properties && properties.length > 0) {
                    const prop = properties[0];
                    const unpaid = prop.tax_records.find(r => r.status !== 'Paid');
                    if (unpaid) {
                        openPaymentModal(unpaid.id, prop.property_id, unpaid.year, unpaid.due_amount);
                    } else {
                        alert(currentLanguage === 'en' ? 'Property has no outstanding dues!' : 'मालमत्तेचा कोणताही कर थकीत नाही!');
                    }
                } else {
                    alert(currentLanguage === 'en' ? 'Property records not found.' : 'मालमत्ता रेकॉर्ड सापडले नाही.');
                }
            } catch (err) {
                alert('Error loading property: ' + err.message);
            }
        }
    } else if (action === 'search') {
        const sInput = document.getElementById('search-input');
        if (sInput) {
            sInput.value = param;
        }
        if (searchForm) {
            searchForm.dispatchEvent(new Event('submit'));
        }
        const searchTabBtn = document.querySelector('.tab-btn[data-tab="search-tab"]');
        if (searchTabBtn) {
            searchTabBtn.click();
        }
    } else if (action === 'chat') {
        const chatInputBox = document.getElementById('chat-input');
        if (chatInputBox) {
            chatInputBox.value = param;
            if (chatForm) {
                chatForm.dispatchEvent(new Event('submit'));
            }
        }
    }
}
window.handleChatAction = handleChatAction;

// Global Text-to-Speech Handler
function speakMessage(msgId) {
    const bubble = document.getElementById(msgId);
    if (!bubble) return;
    
    const speakBtn = bubble.querySelector('.btn-speak-msg');
    if (!speakBtn) return;
    
    if (window.speechSynthesis.speaking && speakBtn.classList.contains('speaking')) {
        window.speechSynthesis.cancel();
        speakBtn.classList.remove('speaking');
        speakBtn.innerHTML = '<i data-lucide="volume-2"></i>';
        safeCreateIcons();
        return;
    }
    
    window.speechSynthesis.cancel();
    document.querySelectorAll('.btn-speak-msg').forEach(btn => {
        btn.classList.remove('speaking');
        btn.innerHTML = '<i data-lucide="volume-2"></i>';
    });
    
    const contentEl = bubble.querySelector('.message-content');
    if (!contentEl) return;
    
    const clone = contentEl.cloneNode(true);
    clone.querySelectorAll('.chat-action-btn, button, code, pre').forEach(el => el.remove());
    let text = clone.innerText || clone.textContent;
    
    text = text.replace(/[\*\`\#]/g, '').trim();
    if (!text) return;
    
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = currentLanguage === 'en' ? 'en-US' : 'mr-IN';
    
    utterance.onstart = () => {
        speakBtn.classList.add('speaking');
        speakBtn.innerHTML = '<i data-lucide="volume-x"></i>';
        safeCreateIcons();
    };
    
    utterance.onend = () => {
        speakBtn.classList.remove('speaking');
        speakBtn.innerHTML = '<i data-lucide="volume-2"></i>';
        safeCreateIcons();
    };
    
    utterance.onerror = () => {
        speakBtn.classList.remove('speaking');
        speakBtn.innerHTML = '<i data-lucide="volume-2"></i>';
        safeCreateIcons();
    };
    
    window.speechSynthesis.speak(utterance);
}
window.speakMessage = speakMessage;

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initLanguage();
    initOnboardingTour();
    initTabs();
    initAuth();
    initCalculator();
    initChatbot();
    initModalBackdropClose();
    
    // Add speech support to default welcome message
    const defaultWelcome = document.getElementById('default-welcome-msg');
    if (defaultWelcome && !defaultWelcome.querySelector('.btn-speak-msg')) {
        const btn = document.createElement('button');
        btn.className = 'btn-speak-msg';
        btn.setAttribute('onclick', "speakMessage('default-welcome-msg')");
        btn.setAttribute('title', "Speak Reply / उत्तर ऐका");
        btn.innerHTML = '<i data-lucide="volume-2"></i>';
        defaultWelcome.appendChild(btn);
        safeCreateIcons();
    }
    
    // Check if token exists
    if (!authToken) {
        document.body.classList.add('gated-mode');
        authModal.classList.add('active');
        toggleAuthForm('register'); // Show sign up page first
    } else {
        checkProfile();
    }
});

// Theme Management
let currentTheme = localStorage.getItem('taxease_theme') || 'dark';

function initTheme() {
    const themeBtn = document.getElementById('theme-toggle-btn');
    if (!themeBtn) return;
    
    // Apply initial theme
    if (currentTheme === 'light') {
        document.body.classList.add('light-theme');
        updateThemeToggleIcons('light');
    } else {
        document.body.classList.remove('light-theme');
        updateThemeToggleIcons('dark');
    }
    
    themeBtn.addEventListener('click', () => {
        if (document.body.classList.contains('light-theme')) {
            document.body.classList.remove('light-theme');
            currentTheme = 'dark';
            localStorage.setItem('taxease_theme', 'dark');
            updateThemeToggleIcons('dark');
        } else {
            document.body.classList.add('light-theme');
            currentTheme = 'light';
            localStorage.setItem('taxease_theme', 'light');
            updateThemeToggleIcons('light');
        }
        
        // Re-render the chart to adjust colors dynamically
        if (authToken && currentUser) {
            loadPaymentTrendsChart();
        }
    });
}

function updateThemeToggleIcons(theme) {
    const sunIcon = document.querySelector('#theme-toggle-btn .sun-icon');
    const moonIcon = document.querySelector('#theme-toggle-btn .moon-icon');
    if (!sunIcon || !moonIcon) return;
    
    if (theme === 'light') {
        sunIcon.style.display = 'none';
        moonIcon.style.display = 'block';
    } else {
        sunIcon.style.display = 'block';
        moonIcon.style.display = 'none';
    }
}

// Translation Mappings (English / Marathi)
const translationMap = {
    en: {
        'logo-sub': 'Municipal Property Tax Portal',
        'btn-login': '<i data-lucide="user"></i> Sign In / Register',
        'tab-search': '<i data-lucide="search"></i> Property Portal',
        'tab-calc': '<i data-lucide="percent"></i> Tax Calculator',
        'tab-history': '<i data-lucide="receipt"></i> My Payments',
        'search-title': 'Verify & Pay Property Tax',
        'search-p': 'Search for property records by entering a **Property ID** (e.g., `PROP001`, `PROP002`) or **Owner Name** (e.g., `John Doe`). Access outstanding invoices, generate receipts, or request guidance from the AI Assistant.',
        'search-placeholder': 'Enter Property ID or Owner Name...',
        'search-btn': 'Search',
        'tag-label': 'Sample IDs:',
        'empty-search': '<i data-lucide="building-2"></i><p>Search for a property to see records, invoices, and transaction logs.</p>',
        'calc-title': 'Estimate Your Property Tax',
        'calc-p': 'Calculate estimated annual property tax based on construction year, area, category, and municipal zone. Our AI assistant can also walk you through these estimations in the chat.',
        'label-area': 'Property Built Area (Sq.Ft.)',
        'label-type': 'Property Category',
        'option-res': 'Residential (1.0x)',
        'option-comm': 'Commercial (1.8x)',
        'option-ind': 'Industrial (2.2x)',
        'label-zone': 'Location Zone',
        'label-year': 'Year of Construction',
        'calc-header': 'Estimated Annual Tax',
        'formula-label': 'Formula:',
        'btn-chat-estimate': '<i data-lucide="message-square"></i> Consult AI About This Estimate',
        'history-title': 'My Property & Payment History',
        'history-p': 'Here are the properties associated with your registered profile and your complete municipal payment receipts.',
        'analytics-title': '<i data-lucide="bar-chart-3" style="width: 18px; height: 18px; color: var(--color-primary);"></i> Payment Analytics & Trends',
        'chat-title': 'TaxEase AI Assistant',
        'chat-status': 'Online • Chatbot',
        'chat-placeholder': 'Ask about PCMC tax, PROP001, due dates, rebates...',
        'copyright': '&copy; 2026 TaxEase AI • Municipal Property Tax Portal. All rights reserved.',
        'terms': 'Terms of Service',
        'privacy': 'Privacy Policy',
        'support': 'Contact Support',
        'chat-welcome-title': '🏛️ Welcome to TaxEase AI — PCMC Assistant!',
        'chat-welcome-text': 'Hello! I am your AI assistant for <strong>Pimpri Chinchwad Municipal Corporation (PCMC)</strong> property tax. Ask me anything about payments, due dates, rebates, or penalties — or try a suggestion below:',
        'residential': 'Residential',
        'commercial': 'Commercial',
        'industrial': 'Industrial'
    },
    mr: {
        'logo-sub': 'महानगरपालिका मालमत्ता कर पोर्टल',
        'btn-login': '<i data-lucide="user"></i> लॉग इन / नोंदणी',
        'tab-search': '<i data-lucide="search"></i> मालमत्ता पोर्टल',
        'tab-calc': '<i data-lucide="percent"></i> कर मोजणी',
        'tab-history': '<i data-lucide="receipt"></i> माझे पेमेंट',
        'search-title': 'तपासा आणि मालमत्ता कर भरा',
        'search-p': 'मालमत्ता आयडी (उदा. `PROP001`, `PROP002`) किंवा मालकाचे नाव (उदा. `John Doe`) प्रविष्ट करून मालमत्ता रेकॉर्ड शोधा. थकीत बिले मिळवा, पावती तयार करा किंवा एआय सहाय्यकाकडून मार्गदर्शन घ्या.',
        'search-placeholder': 'मालमत्ता आयडी किंवा मालकाचे नाव लिहा...',
        'search-btn': 'शोधा',
        'tag-label': 'नमुना आयडी:',
        'empty-search': '<i data-lucide="building-2"></i><p>रेकॉर्ड, बिले आणि व्यवहाराचे लॉग पाहण्यासाठी मालमत्ता शोधा.</p>',
        'calc-title': 'तुमच्या मालमत्ता कराचा अंदाज लावा',
        'calc-p': 'बांधकाम वर्ष, क्षेत्रफळ, श्रेणी आणि महानगरपालिका झोनच्या आधारे अंदाजे वार्षिक मालमत्ता कराची मोजणी करा. आमचा एआय सहाय्यक तुम्हाला चॅटमध्ये या मोजणीबद्दल मार्गदर्शन करू शकतो.',
        'label-area': 'मालमत्तेचे क्षेत्रफळ (चौ. फूट)',
        'label-type': 'मालमत्ता श्रेणी',
        'option-res': 'निवासी (१.०x)',
        'option-comm': 'व्यावसायिक (१.८x)',
        'option-ind': 'औद्योगिक (२.२x)',
        'label-zone': 'स्थान झोन',
        'label-year': 'बांधकामाचे वर्ष',
        'calc-header': 'अंदाजे वार्षिक कर',
        'formula-label': 'सूत्र:',
        'btn-chat-estimate': '<i data-lucide="message-square"></i> या अंदाजाबद्दल एआयचा सल्ला घ्या',
        'history-title': 'माझी मालमत्ता आणि पेमेंट इतिहास',
        'history-p': 'तुमच्या नोंदणीकृत प्रोफाइलशी संबंधित मालमत्ता आणि तुमच्या महानगरपालिकेच्या पेमेंट पावत्या येथे आहेत.',
        'analytics-title': '<i data-lucide="bar-chart-3" style="width: 18px; height: 18px; color: var(--color-primary);"></i> पेमेंट विश्लेषण आणि ट्रेंड',
        'chat-title': 'करसुलभ एआय सहाय्यक',
        'chat-status': 'ऑनलाइन • चॅटबॉट',
        'chat-placeholder': 'PCMC कर, PROP001, देय तारखा, सवलतींबद्दल विचारा...',
        'copyright': '&copy; २०२६ करसुलभ एआय • महानगरपालिका मालमत्ता कर पोर्टल. सर्व हक्क राखीव.',
        'terms': 'सेवा अटी',
        'privacy': 'गोपनीयता धोरण',
        'support': 'सपोर्टशी संपर्क साधा',
        'chat-welcome-title': '🏛️ करसुलभ एआय — PCMC सहाय्यकामध्ये आपले स्वागत आहे!',
        'chat-welcome-text': 'नमस्कार! मी <strong>पिंपरी चिंचवड महानगरपालिका (PCMC)</strong> मालमत्ता करासाठी आपला एआय सहाय्यक आहे. मला पेमेंट्स, देय तारखा, सवलत किंवा दंडाबद्दल काहीही विचारा — किंवा खालीलपैकी एक पर्याय निवडा:',
        'residential': 'निवासी',
        'commercial': 'व्यावसायिक',
        'industrial': 'औद्योगिक'
    }
};

function initLanguage() {
    const langBtn = document.getElementById('lang-toggle-btn');
    if (!langBtn) return;
    
    // Apply initial language
    if (currentLanguage === 'mr') {
        langBtn.textContent = 'ENG';
        applyTranslations('mr');
    } else {
        langBtn.textContent = 'मरा';
        applyTranslations('en');
    }
    
    langBtn.addEventListener('click', () => {
        if (currentLanguage === 'en') {
            currentLanguage = 'mr';
            localStorage.setItem('taxease_lang', 'mr');
            langBtn.textContent = 'ENG';
            applyTranslations('mr');
        } else {
            currentLanguage = 'en';
            localStorage.setItem('taxease_lang', 'en');
            langBtn.textContent = 'मरा';
            applyTranslations('en');
        }
        
        // Re-render calculator breakdown if calculator is active
        const calcForm = document.getElementById('tax-calculator-form');
        if (calcForm) {
            // Trigger range input event to force recalculation and translation
            const calcArea = document.getElementById('calc-area');
            if (calcArea) calcArea.dispatchEvent(new Event('input'));
        }
        
        // Re-render search results if search field has query
        const searchVal = searchInput ? searchInput.value.trim() : '';
        if (searchVal && searchForm) {
            searchForm.dispatchEvent(new Event('submit'));
        }
        
        // Re-render user properties and chart if user is logged in
        if (authToken && currentUser) {
            loadUserProperties();
        }
        
        // Re-render trends chart if user is logged in
        if (authToken && currentUser) {
            loadPaymentTrendsChart();
        }
    });
}

function applyTranslations(lang) {
    const dict = translationMap[lang];
    if (!dict) return;
    
    // Sub-title
    const logoSub = document.querySelector('.logo-text .sub-text');
    if (logoSub) logoSub.textContent = dict['logo-sub'];
    
    // Sign In button (if exists)
    const btnLogin = document.getElementById('btn-show-login');
    if (btnLogin) btnLogin.innerHTML = dict['btn-login'];
    
    // Tabs
    const tabSearch = document.querySelector('.tab-btn[data-tab="search-tab"]');
    if (tabSearch) tabSearch.innerHTML = dict['tab-search'];
    
    const tabCalc = document.querySelector('.tab-btn[data-tab="calc-tab"]');
    if (tabCalc) tabCalc.innerHTML = dict['tab-calc'];
    
    const tabHistory = document.querySelector('.tab-btn[data-tab="history-tab"]');
    if (tabHistory) tabHistory.innerHTML = dict['tab-history'];
    
    // Search Pane
    const searchPane = document.getElementById('search-tab');
    if (searchPane) {
        const title = searchPane.querySelector('.intro-card h2');
        if (title) title.textContent = dict['search-title'];
        const p = searchPane.querySelector('.intro-card p');
        if (p) p.innerHTML = parseMarkdown(dict['search-p']);
        
        const input = document.getElementById('search-input');
        if (input) input.placeholder = dict['search-placeholder'];
        
        const btnSubmit = searchPane.querySelector('.search-form button[type="submit"]');
        if (btnSubmit) btnSubmit.textContent = dict['search-btn'];
        
        const tagLabel = searchPane.querySelector('.tag-label');
        if (tagLabel) tagLabel.textContent = dict['tag-label'];
        
        const emptyState = searchPane.querySelector('.empty-state');
        if (emptyState && !searchPane.querySelector('.property-card')) {
            emptyState.innerHTML = dict['empty-search'];
        }
    }
    
    // Calc Pane
    const calcPane = document.getElementById('calc-tab');
    if (calcPane) {
        const title = calcPane.querySelector('.intro-card h2');
        if (title) title.textContent = dict['calc-title'];
        const p = calcPane.querySelector('.intro-card p');
        if (p) p.innerHTML = parseMarkdown(dict['calc-p']);
        
        const labelArea = calcPane.querySelector('label[for="calc-area"]');
        if (labelArea) labelArea.textContent = dict['label-area'];
        
        const labelType = calcPane.querySelector('label[for="calc-type"]');
        if (labelType) labelType.textContent = dict['label-type'];
        
        const optRes = calcPane.querySelector('#calc-type option[value="Residential"]');
        if (optRes) optRes.textContent = dict['option-res'];
        const optComm = calcPane.querySelector('#calc-type option[value="Commercial"]');
        if (optComm) optComm.textContent = dict['option-comm'];
        const optInd = calcPane.querySelector('#calc-type option[value="Industrial"]');
        if (optInd) optInd.textContent = dict['option-ind'];
        
        const labelZone = calcPane.querySelector('label[for="calc-zone"]');
        if (labelZone) labelZone.textContent = dict['label-zone'];
        
        const labelYear = calcPane.querySelector('label[for="calc-year"]');
        if (labelYear) labelYear.textContent = dict['label-year'];
        
        const rightCardHeader = calcPane.querySelector('.calculation-result-card .calc-header h3');
        if (rightCardHeader) rightCardHeader.textContent = dict['calc-header'];
        
        const formulaLabel = calcPane.querySelector('.formula-row span');
        if (formulaLabel) formulaLabel.textContent = dict['formula-label'];
        
        const btnChat = document.getElementById('btn-chat-estimate');
        if (btnChat) btnChat.innerHTML = dict['btn-chat-estimate'];
    }
    
    // History Pane
    const historyPane = document.getElementById('history-tab');
    if (historyPane) {
        const title = historyPane.querySelector('.intro-card h2');
        if (title) title.textContent = dict['history-title'];
        const p = historyPane.querySelector('.intro-card p');
        if (p) p.innerHTML = dict['history-p'];
        
        const analyticsTitle = historyPane.querySelector('#payment-chart-section h3');
        if (analyticsTitle) analyticsTitle.innerHTML = dict['analytics-title'];
    }
    
    // Chatbot Panel
    const chatTitle = document.querySelector('.chatbot-panel .chat-header h3');
    if (chatTitle) chatTitle.textContent = dict['chat-title'];
    const chatStatus = document.getElementById('bot-status-text');
    if (chatStatus) chatStatus.textContent = dict['chat-status'];
    const chatInput = document.getElementById('chat-input');
    if (chatInput) chatInput.placeholder = dict['chat-placeholder'];
    
    // Welcome message translation
    const welcomeTitle = document.getElementById('welcome-title');
    if (welcomeTitle) welcomeTitle.textContent = dict['chat-welcome-title'];
    const welcomeText = document.getElementById('welcome-text');
    if (welcomeText) welcomeText.innerHTML = dict['chat-welcome-text'];
    
    // Suggestions Buttons
    const suggestions = [
        { query: 'Check status of property PROP001', en: '🔍 Status of PROP001', mr: '🔍 PROP001 ची स्थिती' },
        { query: 'What is the last date for PCMC property tax payment?', en: '📅 PCMC due date?', mr: '📅 PCMC देय तारीख?' },
        { query: 'What discounts and rebates are available on PCMC property tax?', en: '🎁 Rebates & discounts?', mr: '🎁 सवलत आणि सूट?' },
        { query: 'What is the penalty for late payment of PCMC property tax?', en: '⚠️ Late payment penalty?', mr: '⚠️ उशिरा पेमेंट दंड?' },
        { query: 'How do I pay PCMC property tax online?', en: '💻 Pay PCMC tax online', mr: '💻 PCMC कर ऑनलाईन भरा' },
        { query: 'What properties are exempted from paying PCMC property tax?', en: '🚫 Exempted properties?', mr: '🚫 करमुक्त मालमत्ता?' },
        { query: 'Calculate tax for 1500 sqft Commercial in Zone B built in 2018', en: '🧮 Estimate 1500 sqft commercial', mr: '🧮 १५०० चौ.फूट व्यावसायिक अंदाज' },
        { query: 'How do I contact PCMC for property tax help?', en: '📞 PCMC contact info', mr: '📞 PCMC संपर्क माहिती' }
    ];
    
    const suggestBtns = document.querySelectorAll('#chat-suggestions-container .suggest-btn');
    suggestBtns.forEach((btn, idx) => {
        if (suggestions[idx]) {
            btn.textContent = suggestions[idx][lang];
        }
    });
    
    // Footer
    const footerP = document.querySelector('.app-footer .footer-content p');
    if (footerP) footerP.innerHTML = dict['copyright'];
    
    const footerLinks = document.querySelectorAll('.app-footer .footer-link');
    if (footerLinks.length >= 3) {
        footerLinks[0].textContent = dict['terms'];
        footerLinks[1].textContent = dict['privacy'];
        footerLinks[2].textContent = dict['support'];
    }
    
    safeCreateIcons();
}

// 1. Navigation Tabs
function initTabs() {
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabPanes = document.querySelectorAll('.tab-pane');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.getAttribute('data-tab');
            
            // Remove active states
            tabButtons.forEach(b => b.classList.remove('active'));
            tabPanes.forEach(p => p.classList.remove('active'));
            
            // Add active states
            btn.classList.add('active');
            document.getElementById(tabId).classList.add('active');
        });
    });
}

// 2. Authentication Flow
function initAuth() {
    // Open Auth Modal
    btnShowLogin.addEventListener('click', () => {
        authModal.classList.add('active');
        toggleAuthForm('login');
    });
    
    // Close Auth Modal
    btnCloseAuthModal.addEventListener('click', () => {
        if (!document.body.classList.contains('gated-mode')) {
            authModal.classList.remove('active');
        }
    });
    
    // Toggle between Login & Register tabs
    toggleLoginBtn.addEventListener('click', () => toggleAuthForm('login'));
    toggleRegisterBtn.addEventListener('click', () => toggleAuthForm('register'));
    
    // Login Form Submission
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('login-username').value;
        const password = document.getElementById('login-password').value;
        const errorDiv = document.getElementById('login-error');
        errorDiv.textContent = '';
        
        try {
            const response = await apiFetch('/api/auth/login/', {
                method: 'POST',
                body: JSON.stringify({ username, password })
            });
            
            handleAuthSuccess(response.token, response.user);
            authModal.classList.remove('active');
            loginForm.reset();
        } catch (err) {
            errorDiv.textContent = err.message || 'Invalid username or password';
        }
    });

    // Register Form Submission
    registerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('reg-username').value;
        const email = document.getElementById('reg-email').value;
        const password = document.getElementById('reg-password').value;
        const first_name = document.getElementById('reg-firstname').value;
        const last_name = document.getElementById('reg-lastname').value;
        const errorDiv = document.getElementById('register-error');
        errorDiv.textContent = '';
        
        try {
            const response = await apiFetch('/api/auth/register/', {
                method: 'POST',
                body: JSON.stringify({ username, email, password, first_name, last_name })
            });
            
            handleAuthSuccess(response.token, response.user);
            authModal.classList.remove('active');
            registerForm.reset();
        } catch (err) {
            errorDiv.textContent = err.message || 'Registration failed. Try a different username.';
        }
    });
}

function toggleAuthForm(mode) {
    if (mode === 'login') {
        toggleLoginBtn.classList.add('active');
        toggleRegisterBtn.classList.remove('active');
        loginForm.classList.add('active');
        registerForm.classList.remove('active');
        document.getElementById('auth-modal-title').textContent = 'Sign In to TaxEase';
    } else {
        toggleRegisterBtn.classList.add('active');
        toggleLoginBtn.classList.remove('active');
        registerForm.classList.add('active');
        loginForm.classList.remove('active');
        document.getElementById('auth-modal-title').textContent = 'Create TaxEase Account';
    }
}

function handleAuthSuccess(token, user) {
    authToken = token;
    currentUser = user;
    localStorage.setItem('taxease_token', token);
    
    // Remove gated-mode and hide modal
    document.body.classList.remove('gated-mode');
    authModal.classList.remove('active');
    
    // Update Header UI
    headerAuthSection.innerHTML = `
        <div class="user-profile-badge">
            <i data-lucide="user-check"></i>
            <span>Hello, <strong>${user.first_name || user.username}</strong></span>
            <button class="btn btn-secondary btn-sm" onclick="handleLogout()" style="margin-left:12px; padding: 6px 12px; font-size:0.8rem;">Sign Out</button>
        </div>
    `;
    safeCreateIcons();
    
    // Show user payments tab
    document.getElementById('tab-payment-history').style.display = 'flex';
    loadUserProperties();
    
    // Notify chatbot that user logged in
    appendSystemMessage(`*System: You are now logged in as ${user.username}.*`);
}

async function checkProfile() {
    if (!authToken) return;
    
    // Show header skeleton while checking profile
    headerAuthSection.innerHTML = `<div class="header-skeleton-loader"></div>`;
    
    try {
        const data = await apiFetch('/api/auth/profile/');
        handleAuthSuccess(authToken, data.user);
    } catch (err) {
        // Token might have expired or be invalid
        handleLogout();
    }
}

async function handleLogout() {
    // Call server-side logout endpoint
    try {
        await apiFetch('/api/auth/logout/', { method: 'POST' });
    } catch (err) {
        // Proceed with local cleanup even if server call fails
        console.warn('Server logout failed:', err.message);
    }

    authToken = null;
    currentUser = null;
    localStorage.removeItem('taxease_token');
    
    // Reset session ID to prevent chat history leaking into guest mode
    sessionId = 'sess_' + Math.random().toString(36).substr(2, 9) + Date.now().toString(36);
    localStorage.setItem('taxease_session_id', sessionId);
    
    // Enter gated-mode and show sign up
    document.body.classList.add('gated-mode');
    authModal.classList.add('active');
    toggleAuthForm('register');
    
    // Reset Header UI
    headerAuthSection.innerHTML = `
        <button class="btn btn-secondary" id="btn-show-login">
            <i data-lucide="user"></i> Sign In / Register
        </button>
    `;
    // Rebind login button listener
    document.getElementById('btn-show-login').addEventListener('click', () => {
        authModal.classList.add('active');
        toggleAuthForm('login');
    });
    
    safeCreateIcons();
    
    // Destroy chart instance on logout
    if (paymentChartInstance) {
        paymentChartInstance.destroy();
        paymentChartInstance = null;
    }
    const chartSection = document.getElementById('payment-chart-section');
    if (chartSection) chartSection.style.display = 'none';

    // Hide user payments tab and reset its contents
    const historyTabBtn = document.getElementById('tab-payment-history');
    historyTabBtn.style.display = 'none';
    if (historyTabBtn.classList.contains('active')) {
        document.querySelector('.tab-btn[data-tab="search-tab"]').click();
    }
    
    document.getElementById('user-properties-list').innerHTML = '';
}

// 3. User properties listing (My Payments tab)
async function loadUserProperties() {
    const listContainer = document.getElementById('user-properties-list');
    listContainer.innerHTML = `
        <div class="property-card-skeleton">
            <div class="skeleton-badge"></div>
            <div class="skeleton-header">
                <div class="skeleton-title"></div>
                <div class="skeleton-text"></div>
            </div>
            <div class="skeleton-grid">
                <div class="skeleton-grid-item"></div>
                <div class="skeleton-grid-item"></div>
                <div class="skeleton-grid-item"></div>
                <div class="skeleton-grid-item"></div>
            </div>
        </div>
    `;
    
    try {
        const data = await apiFetch('/api/auth/profile/');
        const properties = data.properties;
        
        if (!properties || properties.length === 0) {
            listContainer.innerHTML = `
                <div class="empty-state">
                    <i data-lucide="building"></i>
                    <p>No registered properties found under your account. Use the **Property Portal** to search and view any property in the city database.</p>
                </div>
            `;
            safeCreateIcons();
            return;
        }
        
        listContainer.innerHTML = '';
        properties.forEach(prop => {
            const card = renderPropertyCard(prop);
            listContainer.appendChild(card);
        });
        
        safeCreateIcons();
        loadPaymentTrendsChart(); // Load payment trends analytics
    } catch (err) {
        listContainer.innerHTML = `<div style="color:var(--color-danger); text-align:center; padding:20px;">Error loading user profile: ${err.message}</div>`;
    }
}

// 4. Property Search
if (searchForm) {
    searchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;
        
        searchResults.innerHTML = '<div style="text-align:center; padding: 40px; color: var(--color-text-muted);"><div class="typing-indicator" style="justify-content:center; margin-bottom:8px;"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>Searching municipal database...</div>';
        
        try {
            const properties = await apiFetch(`/api/properties/?q=${encodeURIComponent(query)}`);
            
            if (properties.length === 0) {
                searchResults.innerHTML = `
                    <div class="empty-state">
                        <i data-lucide="alert-circle"></i>
                        <p>No property records found matching "${query}". Try searching by Property ID (e.g. PROP001) or owner name (e.g. John Doe).</p>
                    </div>
                `;
                safeCreateIcons();
                return;
            }
            
            searchResults.innerHTML = '';
            properties.forEach(prop => {
                const card = renderPropertyCard(prop);
                searchResults.appendChild(card);
            });
            
            safeCreateIcons();
        } catch (err) {
            searchResults.innerHTML = `<div style="color:var(--color-danger); text-align:center; padding:40px;">Error searching properties: ${err.message}</div>`;
        }
    });
}

function quickSearch(propId) {
    searchInput.value = propId;
    searchForm.dispatchEvent(new Event('submit'));
}

// Renders a property card element
function renderPropertyCard(prop) {
    const card = document.createElement('div');
    card.className = `property-card glass-card category-${prop.property_type.toLowerCase()}`;
    card.id = `card-${prop.property_id}`;
    
    // Calculate total unpaid due
    const unpaidRecords = prop.tax_records.filter(r => r.status !== 'Paid');
    const totalDue = unpaidRecords.reduce((sum, r) => sum + parseFloat(r.due_amount), 0);
    
    const categoryLabel = currentLanguage === 'en' 
        ? `${prop.property_type} Category` 
        : `${translationMap[currentLanguage][prop.property_type.toLowerCase()] || prop.property_type} श्रेणी`;
    
    const zoneLabel = currentLanguage === 'en' ? 'Zone' : 'झोन';
    const areaLabel = currentLanguage === 'en' ? 'Area (Sq.Ft.)' : 'क्षेत्रफळ (चौ. फूट)';
    const yearLabel = currentLanguage === 'en' ? 'Construction Year' : 'बांधकाम वर्ष';
    const rateLabel = currentLanguage === 'en' ? 'Annual Tax Rate' : 'वार्षिक कर दर';
    
    // Metadata row
    let metaHtml = `
        <div class="prop-badge">${prop.property_id}</div>
        <div class="prop-header-info">
            <div class="prop-title">
                <h3>${prop.owner_name}</h3>
                <div class="prop-owner">${categoryLabel}</div>
            </div>
            <div class="prop-address">
                <i data-lucide="map-pin"></i>
                <span>${prop.address}</span>
            </div>
        </div>
        
        <div class="prop-meta-grid">
            <div class="meta-item">
                <span class="meta-label">${zoneLabel}</span>
                <span class="meta-val">${prop.zone}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">${areaLabel}</span>
                <span class="meta-val">${parseFloat(prop.area_sqft).toLocaleString()} sqft</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">${yearLabel}</span>
                <span class="meta-val">${prop.construction_year}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">${rateLabel}</span>
                <span class="meta-val">₹${parseFloat(prop.annual_rental_value).toLocaleString()}</span>
            </div>
        </div>
    `;
    
    // Invoice / Tax Records list
    let recordsHtml = '';
    if (prop.tax_records && prop.tax_records.length > 0) {
        const invoicesTitle = currentLanguage === 'en' ? 'Tax Invoices' : 'कर देयके';
        recordsHtml += `
            <div class="records-section">
                <h4><i data-lucide="file-text" style="width:16px;height:16px;color:var(--color-primary);"></i> ${invoicesTitle}</h4>
                <div class="invoice-list">
        `;
        
        prop.tax_records.forEach(rec => {
            const statusClass = rec.status.toLowerCase().replace(' ', '-');
            
            const statusTextMap = { 
                'Paid': (currentLanguage === 'en' ? 'Paid' : 'भरलेला'), 
                'Unpaid': (currentLanguage === 'en' ? 'Unpaid' : 'थकीत'), 
                'Partially Paid': (currentLanguage === 'en' ? 'Partially Paid' : 'अंशतः भरलेला') 
            };
            const statusText = statusTextMap[rec.status] || rec.status;
            
            const payText = currentLanguage === 'en' ? 'Pay Now' : 'आता भरा';
            const payBtn = rec.status !== 'Paid' 
                ? `<button class="btn btn-accent btn-sm" onclick="openPaymentModal(${rec.id}, '${prop.property_id}', '${rec.year}', ${rec.due_amount})" style="padding: 5px 12px; font-size:0.75rem;">${payText}</button>`
                : '';
                
            const yearText = currentLanguage === 'en' ? `Year ${rec.year}` : `वर्ष ${rec.year}`;
            const dueText = currentLanguage === 'en' ? `Due Date: ${rec.due_date}` : `देय तारीख: ${rec.due_date}`;
                
            recordsHtml += `
                <div class="invoice-item" id="invoice-${rec.id}">
                    <div class="invoice-meta">
                        <span class="invoice-year">${yearText}</span>
                        <span class="invoice-due">${dueText}</span>
                    </div>
                    <div class="invoice-amount-status">
                        <span class="invoice-val">₹${parseFloat(rec.due_amount).toLocaleString()}</span>
                        <span class="status-tag ${statusClass}">${statusText}</span>
                        ${payBtn}
                    </div>
                </div>
            `;
        });
        
        recordsHtml += `
                </div>
            </div>
        `;
    }
    
    // Payment Transaction History list
    let paymentsHtml = '';
    if (prop.payments && prop.payments.length > 0) {
        const historyTitle = currentLanguage === 'en' ? 'Recent Transactions' : 'अलीकडील व्यवहार';
        paymentsHtml += `
            <div class="records-section" style="border-top:1px solid rgba(255,255,255,0.05); margin-top:12px; padding-top:12px;">
                <h4><i data-lucide="history" style="width:16px;height:16px;color:var(--color-accent);"></i> ${historyTitle}</h4>
                <div class="invoice-list">
        `;
        
        prop.payments.forEach(pay => {
            const dateStr = new Date(pay.payment_date).toLocaleDateString();
            const paidText = currentLanguage === 'en' 
                ? `₹${parseFloat(pay.amount_paid).toLocaleString()} Paid` 
                : `₹${parseFloat(pay.amount_paid).toLocaleString()} भरले`;
                
            const methodText = pay.payment_method === 'Credit Card' 
                ? (currentLanguage === 'en' ? 'Credit Card' : 'क्रेडिट कार्ड')
                : pay.payment_method === 'UPI'
                    ? 'UPI'
                    : (currentLanguage === 'en' ? 'Net Banking' : 'नेट बँकिंग');
                    
            const methodDateText = currentLanguage === 'en'
                ? `Method: ${methodText} | Date: ${dateStr}`
                : `पद्धत: ${methodText} | तारीख: ${dateStr}`;
                
            const successTagText = currentLanguage === 'en' ? 'SUCCESS' : 'यशस्वी';
            
            paymentsHtml += `
                <div class="invoice-item" style="opacity: 0.85; background:rgba(0,0,0,0.1);">
                    <div class="invoice-meta">
                        <span class="invoice-year" style="font-size:0.85rem; font-weight:600;">${paidText}</span>
                        <span class="invoice-due">${methodDateText}</span>
                    </div>
                    <div class="invoice-amount-status">
                        <code style="font-size:0.7rem; color:var(--color-text-muted);">${pay.transaction_id}</code>
                        <span class="status-tag paid" style="font-size:0.65rem;">${successTagText}</span>
                    </div>
                </div>
            `;
        });
        
        paymentsHtml += `
                </div>
            </div>
        `;
    }
    
    card.innerHTML = metaHtml + recordsHtml + paymentsHtml;
    return card;
}

// 5. Interactive Tax Calculator
function initCalculator() {
    if (!calcForm) return;
    
    const calculateLiveEstimate = async () => {
        const area = calcAreaInput.value;
        const type = calcTypeSelect.value;
        const zone = calcZoneSelect.value;
        const year = calcYearInput.value;
        
        // Show loading state
        calcAmountDisplay.style.opacity = 0.5;
        
        try {
            const data = await apiFetch('/api/properties/calculate-tax/', {
                method: 'POST',
                body: JSON.stringify({
                    area_sqft: area,
                    property_type: type,
                    zone: zone,
                    construction_year: year
                })
            });
            
            // Format number
            calcAmountDisplay.textContent = parseFloat(data.estimated_tax).toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });
            
            // Calculate base multiplier factors manually to update explanation UI
            const baseRates = { 'Zone A': 2.00, 'Zone B': 1.50, 'Zone C': 1.00 };
            const typeMultipliers = { 'Residential': 1.0, 'Commercial': 1.8, 'Industrial': 2.2 };
            const age = new Date().getFullYear() - parseInt(year);
            let ageFactor = 1.0;
            let ageDesc = currentLanguage === 'en' ? '< 5 years' : '< ५ वर्षे';
            if (age > 15) {
                ageFactor = 0.8;
                ageDesc = currentLanguage === 'en' ? '> 15 years' : '> १५ वर्षे';
            } else if (age >= 5) {
                ageFactor = 0.9;
                ageDesc = currentLanguage === 'en' ? '5 - 15 years' : '५ - १५ वर्षे';
            }
            
            const baseRateLabel = currentLanguage === 'en' ? 'Base Rate' : 'मूळ दर';
            const catMultiplierLabel = currentLanguage === 'en' ? 'Category Multiplier' : 'श्रेणी गुणक';
            const typeText = currentLanguage === 'en' 
                ? type 
                : (type === 'Residential' ? 'निवासी' : type === 'Commercial' ? 'व्यावसायिक' : 'औद्योगिक');
            const ageFactorLabel = currentLanguage === 'en' ? 'Age Depreciation Factor' : 'वय घसारा घटक';
            const breakdownLabel = currentLanguage === 'en' ? 'Calculation Breakdown' : 'मोजणी तपशील';
            
            calcFormulaBreakdown.innerHTML = `
                <li><span>${baseRateLabel} (${zone}):</span> <strong>₹${baseRates[zone].toFixed(2)} / sqft</strong></li>
                <li><span>${catMultiplierLabel} (${typeText}):</span> <strong>${typeMultipliers[type]}x</strong></li>
                <li><span>${ageFactorLabel} (${ageDesc}):</span> <strong>${ageFactor.toFixed(1)}x</strong></li>
                <li style="margin-top:8px; border-top:1px dashed rgba(255,255,255,0.05); padding-top:8px; color: #fff;">
                    <span>${breakdownLabel}:</span> 
                    <strong>${area} * ₹${baseRates[zone]} * ${typeMultipliers[type]} * ${ageFactor}</strong>
                </li>
            `;
        } catch (err) {
            console.error('Calculation error', err);
        } finally {
            calcAmountDisplay.style.opacity = 1;
        }
    };

    // Range Sliders UI visual binders
    calcAreaInput.addEventListener('input', (e) => {
        calcAreaVal.textContent = currentLanguage === 'en' 
            ? `${e.target.value} sqft` 
            : `${e.target.value} चौ. फूट`;
        calculateLiveEstimate();
    });
    
    calcYearInput.addEventListener('input', (e) => {
        calcYearVal.textContent = e.target.value;
        calculateLiveEstimate();
    });
    
    calcTypeSelect.addEventListener('change', calculateLiveEstimate);
    calcZoneSelect.addEventListener('change', calculateLiveEstimate);
    
    // Initial run
    calculateLiveEstimate();
    
    // Consultation trigger
    document.getElementById('btn-chat-estimate').addEventListener('click', () => {
        const area = calcAreaInput.value;
        const type = calcTypeSelect.value;
        const zone = calcZoneSelect.value;
        const year = calcYearInput.value;
        const estAmount = calcAmountDisplay.textContent;
        
        const typeText = currentLanguage === 'en' 
            ? type 
            : (type === 'Residential' ? 'निवासी' : type === 'Commercial' ? 'व्यावसायिक' : 'औद्योगिक');
            
        const textQuery = currentLanguage === 'en'
            ? `I used the calculator and estimated a tax of ₹${estAmount} for a ${area} sqft ${type} property in ${zone} constructed in ${year}. Can you explain how this is calculated?`
            : `मी कर मोजणी यंत्राचा वापर करून ${zone} मधील ${year} मध्ये बांधलेल्या ${area} चौ. फुटांच्या ${typeText} मालमत्तेसाठी अंदाजे ₹${estAmount} कराचा अंदाज लावला. या मोजणीचे स्पष्टीकरण द्याल का?`;
        
        // Open chatbot
        sendChatMessage(textQuery);
    });
}

// 6. Interactive Payment Gateway Simulator
let currentPaymentInvoiceId = null;

function openPaymentModal(invoiceId, propertyId, year, dueAmount) {
    currentPaymentInvoiceId = invoiceId;
    
    const propCodeLabel = currentLanguage === 'en' ? 'Property Code:' : 'मालमत्ता कोड:';
    const assessPeriodLabel = currentLanguage === 'en' ? 'Tax Assessment Period:' : 'कर आकारणी कालावधी:';
    const fyText = currentLanguage === 'en' ? 'Financial Year' : 'आर्थिक वर्ष';
    const outstandingDuesLabel = currentLanguage === 'en' ? 'Outstanding Dues:' : 'थकीत कर:';
    const chooseMethodLabel = currentLanguage === 'en' ? 'Choose Payment Method' : 'पेमेंट पद्धत निवडा';
    const creditCardLabel = currentLanguage === 'en' ? 'Credit Card' : 'क्रेडिट कार्ड';
    const upiLabel = currentLanguage === 'en' ? 'UPI / Scan QR' : 'UPI / QR स्कॅन';
    const netBankingLabel = currentLanguage === 'en' ? 'Net Banking' : 'नेट बँकिंग';
    const cardNumLabel = currentLanguage === 'en' ? 'Card Number' : 'कार्ड क्रमांक';
    const expiryLabel = currentLanguage === 'en' ? 'Expiry Date' : 'मुदत समाप्ती तारीख';
    const cvvLabel = currentLanguage === 'en' ? 'CVV / CVN' : 'CVV';
    const authorizeLabel = currentLanguage === 'en' ? 'Authorize Secure Payment' : 'सुरक्षित पेमेंट करा';

    paymentModalBody.innerHTML = `
        <div class="payment-summary">
            <div class="payment-sum-row">
                <span>${propCodeLabel}</span>
                <strong>${propertyId}</strong>
            </div>
            <div class="payment-sum-row">
                <span>${assessPeriodLabel}</span>
                <strong>${fyText} ${year}</strong>
            </div>
            <div class="payment-sum-row total">
                <span>${outstandingDuesLabel}</span>
                <span class="accent-text" style="font-weight:800; font-size:1.2rem;">₹${dueAmount.toLocaleString(undefined, {minimumFractionDigits: 2})}</span>
            </div>
        </div>

        <div class="form-group">
            <label>${chooseMethodLabel}</label>
            <div class="payment-method-select">
                <button class="method-btn active" data-method="Credit Card">
                    <i data-lucide="credit-card"></i>
                    <span>${creditCardLabel}</span>
                </button>
                <button class="method-btn" data-method="UPI">
                    <i data-lucide="qr-code"></i>
                    <span>${upiLabel}</span>
                </button>
                <button class="method-btn" data-method="Net Banking">
                    <i data-lucide="landmark"></i>
                    <span>${netBankingLabel}</span>
                </button>
            </div>
        </div>

        <!-- Dynamic Card Form -->
        <div id="payment-method-fields">
            <form id="payment-gateway-form" class="card-details-form">
                <div class="form-group">
                    <label for="card-num">${cardNumLabel}</label>
                    <input type="text" id="card-num" placeholder="4111 2222 3333 4444" required pattern="[0-9 ]{13,19}" maxlength="19">
                </div>
                <div class="form-row">
                    <div class="form-group col-6">
                        <label for="card-expiry">${expiryLabel}</label>
                        <input type="text" id="card-expiry" placeholder="MM/YY" required pattern="(0[1-9]|1[0-2])/[2-9][0-9]" maxlength="5">
                    </div>
                    <div class="form-group col-6">
                        <label for="card-cvv">${cvvLabel}</label>
                        <input type="password" id="card-cvv" placeholder="123" required pattern="[0-9]{3,4}" maxlength="4">
                    </div>
                </div>
                <div class="error-msg" id="payment-error-msg"></div>
                <button type="submit" class="btn btn-accent btn-full" id="btn-submit-payment">
                    <i data-lucide="shield-check"></i> ${authorizeLabel}
                </button>
            </form>
        </div>
    `;
    
    safeCreateIcons();
    
    // Bind method select buttons
    const methodBtns = paymentModalBody.querySelectorAll('.method-btn');
    let selectedMethod = "Credit Card";
    
    methodBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            methodBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            selectedMethod = btn.getAttribute('data-method');
            
            // Switch form input fields based on payment method chosen
            const fieldsContainer = document.getElementById('payment-method-fields');
            if (selectedMethod === "Credit Card") {
                fieldsContainer.innerHTML = `
                    <form id="payment-gateway-form" class="card-details-form">
                        <div class="form-group">
                            <label for="card-num">${cardNumLabel}</label>
                            <input type="text" id="card-num" placeholder="4111 2222 3333 4444" required pattern="[0-9 ]{13,19}" maxlength="19">
                        </div>
                        <div class="form-row">
                            <div class="form-group col-6">
                                <label for="card-expiry">${expiryLabel}</label>
                                <input type="text" id="card-expiry" placeholder="MM/YY" required pattern="(0[1-9]|1[0-2])/[2-9][0-9]" maxlength="5">
                            </div>
                            <div class="form-group col-6">
                                <label for="card-cvv">${cvvLabel}</label>
                                <input type="password" id="card-cvv" placeholder="123" required pattern="[0-9]{3,4}" maxlength="4">
                            </div>
                        </div>
                        <div class="error-msg" id="payment-error-msg"></div>
                        <button type="submit" class="btn btn-accent btn-full" id="btn-submit-payment">
                            <i data-lucide="shield-check"></i> ${authorizeLabel}
                        </button>
                    </form>
                `;
            } else if (selectedMethod === "UPI") {
                const upiScanDesc = currentLanguage === 'en' 
                    ? 'Scan the dynamically generated Municipal QR using any authorized UPI app (GPay, PhonePe, BHIM).' 
                    : 'कोणतेही अधिकृत UPI ॲप (GPay, PhonePe, BHIM) वापरून मनपाचा QR कोड स्कॅन करा.';
                const upiTxnMappingText = currentLanguage === 'en' 
                    ? 'Transaction ID mapping:' 
                    : 'व्यवहार आयडी मॅपिंग:';
                const upiSimBtnText = currentLanguage === 'en' 
                    ? 'Simulate Successful QR Scan & Pay' 
                    : 'यशस्वी QR स्कॅन आणि पे चे सिम्युलेशन करा';
                    
                fieldsContainer.innerHTML = `
                    <div class="card-details-form" style="text-align:center; padding:10px 0;">
                        <p style="font-size:0.85rem; color:var(--color-text-muted); margin-bottom:12px;">${upiScanDesc}</p>
                        <div style="background:#fff; width:160px; height:160px; margin:0 auto; padding:8px; border-radius:12px; display:flex; align-items:center; justify-content:center;">
                            <!-- Mock QR Code -->
                            <img src="https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=taxease-invoice-${invoiceId}" alt="Payment QR" style="width:144px; height:144px;">
                        </div>
                        <p style="font-size:0.75rem; color:var(--color-text-muted); margin-top:8px;">${upiTxnMappingText} <code>MUNI-UPI-${invoiceId}</code></p>
                        <form id="payment-gateway-form">
                            <button type="submit" class="btn btn-accent btn-full" style="margin-top:16px;">
                                <i data-lucide="check-circle-2"></i> ${upiSimBtnText}
                            </button>
                        </form>
                    </div>
                `;
            } else {
                const netBankSelectLabel = currentLanguage === 'en' ? 'Select your Net Banking Institution' : 'तुमची नेट बँकिंग बँक निवडा';
                const netBankPlaceholder = currentLanguage === 'en' ? 'Select Bank...' : 'बँक निवडा...';
                const netBankBtnText = currentLanguage === 'en' ? 'Proceed to Secure Bank Login' : 'बँक लॉगिन वर जा';
                
                fieldsContainer.innerHTML = `
                    <form id="payment-gateway-form" class="card-details-form">
                        <div class="form-group">
                            <label for="bank-select">${netBankSelectLabel}</label>
                            <select id="bank-select" required>
                                <option value="" disabled selected>${netBankPlaceholder}</option>
                                <option value="chase">Chase Bank</option>
                                <option value="bofa">Bank of America</option>
                                <option value="wells">Wells Fargo</option>
                                <option value="citi">Citigroup</option>
                            </select>
                        </div>
                        <div class="error-msg" id="payment-error-msg"></div>
                        <button type="submit" class="btn btn-accent btn-full" id="btn-submit-payment">
                            <i data-lucide="external-link"></i> ${netBankBtnText}
                        </button>
                    </form>
                `;
            }
            safeCreateIcons();
            bindFormSubmission(selectedMethod, dueAmount);
        });
    });

    // Initial binding
    bindFormSubmission(selectedMethod, dueAmount);

    paymentModal.classList.add('active');
}

function bindFormSubmission(method, amount) {
    const pForm = document.getElementById('payment-gateway-form');
    pForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const submitBtn = pForm.querySelector('button[type="submit"]');
        const errorDiv = document.getElementById('payment-error-msg');
        if (errorDiv) errorDiv.textContent = '';
        
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<div class="typing-indicator" style="justify-content:center;"><div class="typing-dot" style="background:#fff;"></div><div class="typing-dot" style="background:#fff;"></div><div class="typing-dot" style="background:#fff;"></div></div>';
        
        try {
            // Call Payment API
            const result = await apiFetch('/api/payments/pay/', {
                method: 'POST',
                body: JSON.stringify({
                    tax_record_id: currentPaymentInvoiceId,
                    payment_method: method,
                    amount_paid: amount
                })
            });
            
            // Show Success screen in modal
            showPaymentSuccessScreen(result.transaction, result.status);
            
            // Refresh property records in list
            if (currentUser) {
                loadUserProperties();
            }
            
            // Trigger auto search refresh if search tab is viewing
            const searchVal = searchInput.value.trim();
            if (searchVal) {
                searchForm.dispatchEvent(new Event('submit'));
            }
            
            // Inform Chatbot
            appendSystemMessage(`*System: Paid ₹${amount.toLocaleString()} for Invoice ID ${currentPaymentInvoiceId} via ${method}. Transaction: ${result.transaction.transaction_id}.*`);
            
        } catch (err) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<i data-lucide="shield-check"></i> Authorize Secure Payment`;
            safeCreateIcons();
            if (errorDiv) errorDiv.textContent = err.message || 'Payment authentication failed. Try again.';
        }
    });
}

function showPaymentSuccessScreen(txn, invoiceStatus) {
    const paymentDateStr = new Date(txn.payment_date).toLocaleString();
    
    const successTitleText = currentLanguage === 'en' ? 'Payment Successful!' : 'पेमेंट यशस्वी झाले!';
    const successDescText = currentLanguage === 'en' 
        ? 'Your property tax payment has been processed and authorized securely by municipal clearance.' 
        : 'तुमचे मालमत्ता कर पेमेंट महानगरपालिके द्वारे यशस्वीरित्या प्राप्त झाले आहे.';
        
    const receiptTitleText = currentLanguage === 'en' ? 'MUNICIPALITY TRANSACTION RECEIPT' : 'महानगरपालिका व्यवहार पावती';
    const txnIdLabel = currentLanguage === 'en' ? 'Transaction ID:' : 'व्यवहार आयडी:';
    const propCodeLabel = currentLanguage === 'en' ? 'Property Code:' : 'मालमत्ता कोड:';
    const methodChosenLabel = currentLanguage === 'en' ? 'Method Chosen:' : 'वापरलेली पद्धत:';
    const authDateLabel = currentLanguage === 'en' ? 'Authorized Date:' : 'अधिकृत तारीख:';
    const amountTransactedLabel = currentLanguage === 'en' ? 'Amount Transacted:' : 'एकूण भरलेली रक्कम:';
    const printBtnText = currentLanguage === 'en' ? 'Print' : 'प्रिंट';
    const downloadBtnText = currentLanguage === 'en' ? 'Download' : 'डाउनलोड';
    const doneBtnText = currentLanguage === 'en' ? 'Done & Close' : 'पूर्ण आणि बंद करा';

    paymentModalBody.innerHTML = `
        <div class="payment-success-state">
            <div class="success-icon-circle">
                <i data-lucide="check"></i>
            </div>
            <h3>${successTitleText}</h3>
            <p>${successDescText}</p>
            
            <div class="receipt-card">
                <div style="font-weight:700; border-bottom:1px dashed rgba(255,255,255,0.1); padding-bottom:8px; margin-bottom:8px; font-size:0.85rem; text-align:center; color:#fff;">${receiptTitleText}</div>
                <div class="receipt-row">
                    <span>${txnIdLabel}</span>
                    <span>${txn.transaction_id}</span>
                </div>
                <div class="receipt-row">
                    <span>${propCodeLabel}</span>
                    <span>${txn.property_id}</span>
                </div>
                <div class="receipt-row">
                    <span>${methodChosenLabel}</span>
                    <span>${currentLanguage === 'en' ? txn.payment_method : (txn.payment_method === 'Credit Card' ? 'क्रेडिट कार्ड' : txn.payment_method === 'UPI' ? 'UPI' : 'नेट बँकिंग')}</span>
                </div>
                <div class="receipt-row">
                    <span>${authDateLabel}</span>
                    <span>${paymentDateStr}</span>
                </div>
                <hr style="border:none; border-top:1px dashed rgba(255,255,255,0.08); margin:6px 0;">
                <div class="receipt-row" style="font-size:0.9rem; font-weight:700; color:#fff;">
                    <span>${amountTransactedLabel}</span>
                    <span>₹${parseFloat(txn.amount_paid).toLocaleString(undefined, {minimumFractionDigits: 2})}</span>
                </div>
            </div>
            
            <div style="display:flex; gap:10px; width:100%; flex-wrap: wrap; margin-bottom: 8px;">
                <button class="btn btn-secondary" id="btn-print-receipt" style="flex: 1; min-width: 110px;">
                    <i data-lucide="printer"></i> ${printBtnText}
                </button>
                <button class="btn btn-secondary" id="btn-download-receipt" style="flex: 1; min-width: 110px;">
                    <i data-lucide="download"></i> ${downloadBtnText}
                </button>
            </div>
            <button class="btn btn-primary btn-full" id="btn-close-payment-success">${doneBtnText}</button>
        </div>
    `;
    
    safeCreateIcons();
    
    document.getElementById('btn-print-receipt').addEventListener('click', () => {
        const printWindow = window.open('', '_blank', 'width=650,height=750');
        const paymentDateStr = new Date(txn.payment_date).toLocaleString();
        
        printWindow.document.write(`
            <html>
            <head>
                <title>${currentLanguage === 'en' ? 'PCMC TaxEase Receipt' : 'PCMC करसुलभ पावती'} - ${txn.transaction_id}</title>
                <style>
                    body {
                        font-family: 'Outfit', 'Inter', Arial, sans-serif;
                        padding: 40px;
                        color: #1e293b;
                        background: #fff;
                    }
                    .receipt-container {
                        border: 2px solid #e2e8f0;
                        padding: 30px;
                        border-radius: 12px;
                        position: relative;
                        background: radial-gradient(circle at 50% 50%, rgba(59, 130, 246, 0.02) 0%, rgba(255, 255, 255, 0) 70%);
                    }
                    .receipt-header {
                        text-align: center;
                        border-bottom: 2px double #cbd5e1;
                        padding-bottom: 20px;
                        margin-bottom: 24px;
                    }
                    .receipt-header h1 {
                        font-size: 1.4rem;
                        margin: 0;
                        color: #0f172a;
                        font-weight: 800;
                    }
                    .receipt-header p {
                        font-size: 0.85rem;
                        color: #64748b;
                        margin: 4px 0 0 0;
                        letter-spacing: 0.5px;
                    }
                    .receipt-grid {
                        display: grid;
                        grid-template-columns: 1fr 1fr;
                        gap: 20px;
                        margin-bottom: 24px;
                    }
                    .info-block h3 {
                        font-size: 0.85rem;
                        text-transform: uppercase;
                        color: #64748b;
                        margin: 0 0 8px 0;
                        letter-spacing: 0.5px;
                    }
                    .info-block p {
                        font-size: 0.95rem;
                        font-weight: 600;
                        color: #0f172a;
                        margin: 4px 0;
                    }
                    .receipt-table {
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 10px;
                        margin-bottom: 30px;
                    }
                    .receipt-table th {
                        background: #f8fafc;
                        color: #475569;
                        text-align: left;
                        padding: 10px 12px;
                        font-size: 0.8rem;
                        text-transform: uppercase;
                        font-weight: 700;
                        border-bottom: 2px solid #e2e8f0;
                    }
                    .receipt-table td {
                        padding: 12px;
                        font-size: 0.9rem;
                        border-bottom: 1px solid #f1f5f9;
                    }
                    .receipt-footer {
                        border-top: 1px dashed #cbd5e1;
                        padding-top: 20px;
                        display: flex;
                        justify-content: space-between;
                        align-items: center;
                    }
                    .stamp-seal {
                        width: 90px;
                        height: 90px;
                        border: 3px double #10b981;
                        border-radius: 50%;
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        justify-content: center;
                        color: #10b981;
                        font-size: 0.6rem;
                        font-weight: 800;
                        transform: rotate(-12deg);
                        opacity: 0.85;
                    }
                    .signature-block {
                        text-align: right;
                        font-size: 0.85rem;
                        color: #64748b;
                    }
                    .signature-line {
                        width: 150px;
                        border-bottom: 1px solid #94a3b8;
                        margin-bottom: 8px;
                    }
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="receipt-header">
                        <h1>पिंपरी चिंचवड महानगरपालिका</h1>
                        <h1>Pimpri Chinchwad Municipal Corporation</h1>
                        <p>${currentLanguage === 'en' ? 'OFFICIAL PROPERTY TAX PAYMENT RECEIPT' : 'अधिकृत मालमत्ता कर पेमेंट पावती'}</p>
                    </div>
                    
                    <div class="receipt-grid">
                        <div class="info-block">
                            <h3>${currentLanguage === 'en' ? 'Property Account Info' : 'मालमत्ता खाते माहिती'}</h3>
                            <p>${currentLanguage === 'en' ? 'Property ID' : 'मालमत्ता आयडी'}: ${txn.property_id}</p>
                            <p>${currentLanguage === 'en' ? 'Assessed Category' : 'आकारणी श्रेणी'}: ${currentUser ? (currentLanguage === 'en' ? 'Registered Profile' : 'नोंदणीकृत प्रोफाइल') : (currentLanguage === 'en' ? 'Guest Profile' : 'पाहुणे प्रोफाइल')}</p>
                        </div>
                        <div class="info-block" style="text-align: right;">
                            <h3>${currentLanguage === 'en' ? 'Transaction Reference' : 'व्यवहार संदर्भ'}</h3>
                            <p>${currentLanguage === 'en' ? 'Receipt No' : 'पावती क्र.'}: TXN-${txn.transaction_id.slice(-6).toUpperCase()}</p>
                            <p>${currentLanguage === 'en' ? 'Date' : 'तारीख'}: ${paymentDateStr}</p>
                        </div>
                    </div>
                    
                    <table class="receipt-table">
                        <thead>
                            <tr>
                                <th>${currentLanguage === 'en' ? 'Description / तपशील' : 'तपशील / Description'}</th>
                                <th>${currentLanguage === 'en' ? 'Payment Method / पद्धत' : 'पद्धत / Payment Method'}</th>
                                <th style="text-align: right;">${currentLanguage === 'en' ? 'Amount Transacted / एकूण रक्कम' : 'एकूण रक्कम / Amount Transacted'}</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>${currentLanguage === 'en' ? 'Municipal Property Tax Dues Clearance' : 'महानगरपालिका मालमत्ता कर थकबाकी फेड'}</td>
                                <td>${currentLanguage === 'en' ? txn.payment_method : (txn.payment_method === 'Credit Card' ? 'क्रेडिट कार्ड' : txn.payment_method === 'UPI' ? 'UPI' : 'नेट बँकिंग')}</td>
                                <td style="text-align: right; font-weight: 700; font-size: 1.1rem; color: #0f172a;">₹${parseFloat(txn.amount_paid).toLocaleString(undefined, {minimumFractionDigits: 2})}</td>
                            </tr>
                        </tbody>
                    </table>
                    
                    <div class="receipt-footer">
                        <div class="stamp-seal">
                            <span>PCMC TAX</span>
                            <span style="font-size:0.75rem; margin:2px 0;">${currentLanguage === 'en' ? 'PAID' : 'भरले'}</span>
                            <span>MUNICIPALITY</span>
                        </div>
                        <div class="signature-block">
                            <div class="signature-line"></div>
                            <span>${currentLanguage === 'en' ? 'Authorized Tax Commissioner' : 'अधिकृत कर आयुक्त'}</span>
                            <p style="margin: 2px 0 0 0; font-size:0.7rem;">Pimpri Chinchwad, Maharashtra</p>
                        </div>
                    </div>
                </div>
            </body>
            </html>
        `);
        printWindow.document.close();
        printWindow.print();
    });
    
    document.getElementById('btn-download-receipt').addEventListener('click', () => {
        const downloadUrl = `/api/payments/receipt/${txn.transaction_id}/download/`;
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = `TaxEase_Receipt_${txn.transaction_id}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    });
    
    document.getElementById('btn-close-payment-success').addEventListener('click', () => {
        paymentModal.classList.remove('active');
    });
}

// Close Payment Modal
btnClosePaymentModal.addEventListener('click', () => {
    paymentModal.classList.remove('active');
});

// Click-outside-to-close for modals
function initModalBackdropClose() {
    authModal.addEventListener('click', (e) => {
        if (e.target === authModal && !document.body.classList.contains('gated-mode')) {
            authModal.classList.remove('active');
        }
    });
    paymentModal.addEventListener('click', (e) => {
        if (e.target === paymentModal) {
            paymentModal.classList.remove('active');
        }
    });
}

// 7. AI Chatbot Portal
function initChatbot() {
    if (!chatForm) return;
    
    // Load previous chat history from server
    loadChatHistory();
    
    // Bind chat suggestion buttons
    const suggestBtns = chatSuggestions.querySelectorAll('.suggest-btn');
    suggestBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const query = btn.getAttribute('data-query');
            sendChatMessage(query);
        });
    });

    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const text = chatInput.value.trim();
        if (!text) return;
        
        chatInput.value = '';
        sendChatMessage(text);
    });

    initVoiceInput();
}

function initVoiceInput() {
    const micBtn = document.getElementById('btn-mic-input');
    const chatInput = document.getElementById('chat-input');
    if (!micBtn || !chatInput) return;
    
    // Check browser support
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        micBtn.style.display = 'none';
        return;
    }
    
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    
    let isListening = false;
    
    recognition.onstart = () => {
        isListening = true;
        micBtn.classList.add('mic-listening');
        micBtn.innerHTML = '<i data-lucide="mic-off"></i>';
        micBtn.style.borderColor = 'var(--color-danger)';
        micBtn.style.color = 'var(--color-danger)';
        chatInput.placeholder = currentLanguage === 'en' 
            ? 'Listening... Speak now.' 
            : 'ऐकत आहे... आता बोला.';
        safeCreateIcons();
    };
    
    recognition.onend = () => {
        isListening = false;
        micBtn.classList.remove('mic-listening');
        micBtn.innerHTML = '<i data-lucide="mic"></i>';
        micBtn.style.borderColor = '';
        micBtn.style.color = '';
        chatInput.placeholder = translationMap[currentLanguage]['chat-placeholder'];
        safeCreateIcons();
    };
    
    recognition.onerror = (event) => {
        console.error('Speech recognition error', event.error);
        recognition.stop();
    };
    
    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        chatInput.value = transcript;
        
        setTimeout(() => {
            if (chatInput.value.trim()) {
                chatForm.dispatchEvent(new Event('submit'));
            }
        }, 800);
    };
    
    micBtn.addEventListener('click', () => {
        if (isListening) {
            recognition.stop();
        } else {
            recognition.lang = currentLanguage === 'en' ? 'en-US' : 'mr-IN';
            recognition.start();
        }
    });
}

async function loadChatHistory() {
    // Send a silent ping to retrieve existing chat history for this session
    try {
        const response = await apiFetch('/api/chatbot/chat/', {
            method: 'POST',
            body: JSON.stringify({
                message: '__load_history__',
                session_id: sessionId,
                lang: currentLanguage
            })
        });
        
        if (response.history && response.history.length > 1) {
            // Clear default welcome message
            chatContainer.innerHTML = '';
            
            // Render all history messages except the __load_history__ ones
            response.history.forEach(msg => {
                if (msg.message === '__load_history__') return;
                if (msg.message.includes('__load_history__')) return;
                appendMessageBubble(msg.sender, msg.message);
            });
            
            appendSystemMessage('*Previous session messages loaded.*');
        }
    } catch (err) {
        // Silently fail — user just sees the default welcome
        console.log('No previous chat history to load.');
    }
}

async function sendChatMessage(messageText) {
    if (!messageText) return;
    
    // Append User Message bubble
    appendMessageBubble('User', messageText);
    
    // Append Typing Indicator
    const typingBubble = appendTypingIndicator();
    
    // Disable inputs
    chatInput.disabled = true;
    btnSendChat.disabled = true;
    
    try {
        const response = await apiFetch('/api/chatbot/chat/', {
            method: 'POST',
            body: JSON.stringify({
                message: messageText,
                session_id: sessionId,
                lang: currentLanguage,
                state: chatSessionState
            })
        });
        
        // Save state if returned
        if (response.state) {
            chatSessionState = response.state;
        } else {
            chatSessionState = {};
        }
        
        // Remove typing indicator
        typingBubble.remove();
        
        // Append Bot Response bubble
        appendMessageBubble('Bot', response.response);
        
    } catch (err) {
        typingBubble.remove();
        appendMessageBubble('Bot', `*System Error: Failed to fetch response. ${err.message}*`);
    } finally {
        chatInput.disabled = false;
        btnSendChat.disabled = false;
        chatInput.focus();
        // Scroll bottom
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }
}

function appendMessageBubble(sender, text) {
    const bubble = document.createElement('div');
    bubble.className = `message ${sender.toLowerCase()}-message`;
    
    const msgId = `msg-${Math.random().toString(36).substr(2, 9)}`;
    bubble.id = msgId;
    
    const parsedHtml = parseMarkdown(text);
    
    let speakBtnHtml = '';
    if (sender.toLowerCase() === 'bot') {
        speakBtnHtml = `
            <button class="btn-speak-msg" onclick="speakMessage('${msgId}')" title="Speak Reply / उत्तर ऐका">
                <i data-lucide="volume-2"></i>
            </button>
        `;
    }
    
    bubble.innerHTML = `
        <div class="message-content">
            ${parsedHtml}
        </div>
        ${speakBtnHtml}
    `;
    
    chatContainer.appendChild(bubble);
    chatContainer.scrollTop = chatContainer.scrollHeight;
    safeCreateIcons();
    return bubble;
}

function appendSystemMessage(text) {
    const bubble = document.createElement('div');
    bubble.className = 'message bot-message';
    bubble.style.opacity = 0.7;
    bubble.innerHTML = `
        <div class="message-content" style="background: rgba(0,0,0,0.15); font-style: italic; font-size: 0.8rem; padding: 6px 12px; border-radius:4px;">
            ${text}
        </div>
    `;
    chatContainer.appendChild(bubble);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

function appendTypingIndicator() {
    const bubble = document.createElement('div');
    bubble.className = 'message bot-message typing-bubble';
    bubble.innerHTML = `
        <div class="message-content" style="padding: 10px 16px;">
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        </div>
    `;
    chatContainer.appendChild(bubble);
    chatContainer.scrollTop = chatContainer.scrollHeight;
    return bubble;
}

function clearChatHistory() {
    chatSessionState = {};
    chatContainer.innerHTML = '';
    appendSystemMessage('*System: Chat session has been cleared.*');
}

async function loadPaymentTrendsChart() {
    const chartSection = document.getElementById('payment-chart-section');
    if (!chartSection) return;
    
    try {
        const payments = await apiFetch('/api/payments/trends/');
        
        if (!payments || payments.length === 0) {
            chartSection.style.display = 'none';
            return;
        }
        
        chartSection.style.display = 'block';
        
        // Aggregate payment amounts by property ID
        const aggregates = {};
        payments.forEach(p => {
            const propId = p.property_id || `PROP-${p.property}`;
            aggregates[propId] = (aggregates[propId] || 0) + parseFloat(p.amount_paid);
        });
        
        const labels = Object.keys(aggregates);
        const dataValues = Object.values(aggregates);
        
        // Get canvas context
        const ctx = document.getElementById('payment-trends-chart').getContext('2d');
        
        // Destroy existing chart if it exists to prevent overlap
        if (paymentChartInstance) {
            paymentChartInstance.destroy();
        }
        
        // Fetch current CSS theme values
        const isLightTheme = document.body.classList.contains('light-theme');
        const textColor = isLightTheme ? '#475569' : '#94a3b8';
        const gridColor = isLightTheme ? 'rgba(0, 0, 0, 0.05)' : 'rgba(255, 255, 255, 0.05)';
        
        // Create chart gradients
        const gradient = ctx.createLinearGradient(0, 0, 0, 220);
        if (isLightTheme) {
            gradient.addColorStop(0, 'rgba(37, 99, 235, 0.85)');
            gradient.addColorStop(1, 'rgba(59, 130, 246, 0.05)');
        } else {
            gradient.addColorStop(0, 'rgba(16, 185, 129, 0.85)');
            gradient.addColorStop(1, 'rgba(16, 185, 129, 0.02)');
        }
        
        const chartLabel = currentLanguage === 'en' ? 'Total Paid (₹)' : 'एकूण भरलेला कर (₹)';
        const chartTooltipPrefix = currentLanguage === 'en' ? ' Paid' : ' भरलेला कर';

        paymentChartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: chartLabel,
                    data: dataValues,
                    backgroundColor: gradient,
                    borderColor: isLightTheme ? '#2563eb' : '#10b981',
                    borderWidth: 1.5,
                    borderRadius: 8,
                    maxBarThickness: 50
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        backgroundColor: isLightTheme ? 'rgba(255,255,255,0.95)' : 'rgba(15,23,42,0.95)',
                        titleColor: isLightTheme ? '#0f172a' : '#fff',
                        bodyColor: isLightTheme ? '#0f172a' : '#fff',
                        borderColor: isLightTheme ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.08)',
                        borderWidth: 1,
                        padding: 10,
                        callbacks: {
                            label: function(context) {
                                return `${chartTooltipPrefix}: ₹${context.raw.toLocaleString(undefined, {minimumFractionDigits: 2})}`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        grid: {
                            display: false
                        },
                        ticks: {
                            color: textColor,
                            font: {
                                family: 'Inter',
                                size: 11
                            }
                        }
                    },
                    y: {
                        grid: {
                            color: gridColor
                        },
                        ticks: {
                            color: textColor,
                            font: {
                                family: 'Inter',
                                size: 11
                            },
                            callback: function(value) {
                                return '₹' + value.toLocaleString();
                            }
                        }
                    }
                }
            }
        });
    } catch (err) {
        console.error('Error loading payment trends chart:', err);
        chartSection.style.display = 'none';
    }
}

// 8. Onboarding Walkthrough Tour
let tourCurrentStep = 0;
let tourOverlay = null;
let tourPopover = null;

function initOnboardingTour() {
    const takeTourBtn = document.getElementById('btn-take-tour');
    if (!takeTourBtn) return;
    
    // Auto-start tour for first-time visitors after login
    const hasTakenTour = localStorage.getItem('taxease_tour_taken');
    if (!hasTakenTour && authToken) {
        setTimeout(() => startTour(), 1800);
    }
    
    takeTourBtn.addEventListener('click', () => startTour());
}

function startTour() {
    endTour();
    
    tourOverlay = document.createElement('div');
    tourOverlay.className = 'tour-overlay';
    document.body.appendChild(tourOverlay);
    
    tourPopover = document.createElement('div');
    tourPopover.className = 'tour-popover glass-card';
    document.body.appendChild(tourPopover);
    
    tourCurrentStep = 0;
    renderTourStep();
}

function renderTourStep() {
    const steps = [
        {
            element: '#btn-take-tour',
            title: { en: 'Take a Tour', mr: 'मार्गदर्शित फेरफटका' },
            text: { en: 'Click here anytime to repeat this portal walkthrough guide.', mr: 'या पोर्टलचे मार्गदर्शक पुन्हा पाहण्यासाठी केव्हाही येथे क्लिक करा.' },
            position: 'bottom-right'
        },
        {
            element: '.tab-btn[data-tab="search-tab"]',
            title: { en: 'Property Portal', mr: 'मालमत्ता पोर्टल' },
            text: { en: 'Search for properties using Property ID (e.g. PROP001) or owner name. View invoice receipts and pay outstanding dues.', mr: 'प्रॉपर्टी आयडी (उदा. PROP001) किंवा मालकाचे नाव वापरून मालमत्ता शोधा, बिले पहा आणि थकीत कर भरा.' },
            position: 'bottom'
        },
        {
            element: '.tab-btn[data-tab="calc-tab"]',
            title: { en: 'Tax Calculator', mr: 'कर मोजणी' },
            text: { en: 'Interactively estimate property taxes by selecting built area, property categories, location zones, and age.', mr: 'क्षेत्रफळ, मालमत्ता श्रेणी, झोन आणि बांधकाम वर्ष निवडून तुमच्या मालमत्ता कराचा झटपट अंदाज लावा.' },
            position: 'bottom'
        },
        {
            element: '.chatbot-panel',
            title: { en: 'AI Assistant Console', mr: 'एआय सहाय्यक' },
            text: { en: 'Ask our smart AI assistant about PCMC regulations, due dates, exemptions, rebates, or calculations.', mr: 'PCMC नियम, देय तारखा, सवलती किंवा मालमत्ता कर मोजणीबद्दल आमच्या हुशार एआय सहाय्यकाला विचारा.' },
            position: 'left'
        }
    ];
    
    if (tourCurrentStep >= steps.length) {
        endTour();
        localStorage.setItem('taxease_tour_taken', 'true');
        return;
    }
    
    const step = steps[tourCurrentStep];
    const targetEl = document.querySelector(step.element);
    
    document.querySelectorAll('.tour-highlight').forEach(el => el.classList.remove('tour-highlight'));
    
    if (!targetEl || targetEl.offsetParent === null) {
        tourCurrentStep++;
        renderTourStep();
        return;
    }
    
    targetEl.classList.add('tour-highlight');
    
    const rect = targetEl.getBoundingClientRect();
    const scrollX = window.scrollX;
    const scrollY = window.scrollY;
    
    tourPopover.style.position = 'absolute';
    
    if (step.position === 'bottom') {
        tourPopover.style.top = `${rect.bottom + scrollY + 12}px`;
        tourPopover.style.left = `${rect.left + scrollX + (rect.width / 2) - 150}px`;
    } else if (step.position === 'bottom-right') {
        tourPopover.style.top = `${rect.bottom + scrollY + 12}px`;
        tourPopover.style.left = `${rect.right + scrollX - 300}px`;
    } else if (step.position === 'left') {
        tourPopover.style.top = `${rect.top + scrollY + 10}px`;
        tourPopover.style.left = `${rect.left + scrollX - 320}px`;
    } else {
        tourPopover.style.top = `${rect.bottom + scrollY + 12}px`;
        tourPopover.style.left = `${rect.left + scrollX}px`;
    }
    
    const titleText = step.title[currentLanguage];
    const descText = step.text[currentLanguage];
    const nextBtnText = tourCurrentStep === steps.length - 1 
        ? (currentLanguage === 'en' ? 'Finish' : 'पूर्ण करा') 
        : (currentLanguage === 'en' ? 'Next' : 'पुढे');
    const skipBtnText = currentLanguage === 'en' ? 'Skip' : 'वगळा';
    
    tourPopover.innerHTML = `
        <div style="padding: 16px; width: 300px; display:flex; flex-direction:column; gap:8px;">
            <h4 style="font-family: var(--font-heading); font-size:1rem; font-weight:700; color:#fff;">${titleText}</h4>
            <p style="font-size:0.8rem; color:var(--color-text-muted); line-height:1.4;">${descText}</p>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:8px;">
                <button class="btn btn-secondary btn-sm" onclick="endTour()" style="font-size:0.75rem; padding: 4px 10px;">${skipBtnText}</button>
                <div style="font-size:0.75rem; color:var(--color-text-muted);">${tourCurrentStep + 1} / ${steps.length}</div>
                <button class="btn btn-primary btn-sm" onclick="nextTourStep()" style="font-size:0.75rem; padding: 4px 12px;">${nextBtnText}</button>
            </div>
        </div>
    `;
    
    targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function nextTourStep() {
    tourCurrentStep++;
    renderTourStep();
}

function endTour() {
    document.querySelectorAll('.tour-highlight').forEach(el => el.classList.remove('tour-highlight'));
    if (tourOverlay) {
        tourOverlay.remove();
        tourOverlay = null;
    }
    if (tourPopover) {
        tourPopover.remove();
        tourPopover = null;
    }
}

// Bind to window for direct element inline execution
window.startTour = startTour;
window.nextTourStep = nextTourStep;
window.endTour = endTour;
