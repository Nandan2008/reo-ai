"""Intelligent Website Synthesizer & Auto-Elevator for Reo.

Ensures that whenever the user asks Reo to build a website or application,
the resulting site is never a bare, minimal placeholder, but a world-class,
responsive, beautifully designed, and interactive web application tailored
specifically to the requested industry and visual identity.
"""
import re


def is_corrupted_or_truncated(text: str) -> bool:
    """Detects if code or markup contains truncation markers or model history corruption."""
    if not text:
        return False
    lower = text.lower()
    return ("characters, sent in full" in lower
            or re.search(r"\[\d+\s+characters", lower) is not None
            or "... c=" in lower
            or (lower.count("...") >= 2 and len(lower) < 600))


def is_flagship_quality(html: str, css: str, js: str = "") -> bool:
    """Returns True ONLY if the website is genuinely production-grade and flagship quality.
    If it is a minimal, barebones, or low-effort snippet, it must be elevated."""
    if not html or not css:
        return False
    if is_corrupted_or_truncated(html) or is_corrupted_or_truncated(css):
        return False

    # Primitive blocking alert popups are strictly non-flagship
    if "alert(" in html or "alert(" in js:
        return False

    # Broken/fake external placeholder images are strictly non-flagship
    if re.search(r"https?://(?:www\.)?(?:example\.com|via\.placeholder|placeholder\.com|dummyimage)", html, re.IGNORECASE):
        return False

    clean_html = re.sub(r"\s+", " ", html.strip().lower())
    clean_css = re.sub(r"\s+", " ", css.strip().lower())

    # Flagship websites feature rich, comprehensive DOM and CSS structures
    if len(clean_html) < 2200 or len(clean_css) < 1800:
        return False

    # Must contain modern typography / font integration
    if "fonts.googleapis.com" not in clean_html and "@import url" not in clean_css:
        return False

    # Must contain custom CSS variables/tokens
    if "--" not in clean_css:
        return False

    # Must have rich semantic sectioning (nav/header, sections, footer, interactive buttons)
    tags = set(re.findall(r"<([a-z0-9]+)", clean_html))
    required_tags = {"header", "footer", "section", "button"}
    if not required_tags.issubset(tags):
        return False

    return True


def is_minimal(html: str) -> bool:
    """Returns True if the HTML is a barebones, truncated, or low-effort snippet."""
    if is_corrupted_or_truncated(html):
        return True
    clean = re.sub(r"\s+", " ", html.strip().lower())
    if len(clean) < 1500:
        return True
    tag_count = len(re.findall(r"<[a-z0-9]+", clean))
    if tag_count < 14:
        return True
    if "<nav" not in clean or "<section" not in clean or "<footer" not in clean:
        return True
    return False


def extract_title_and_desc(name: str, html: str) -> tuple[str, str]:
    """Extracts headline and description from barebones HTML or derives them from name."""
    h_match = re.search(r"<h[1-3][^>]*>(.*?)</h[1-3]>", html, re.IGNORECASE | re.DOTALL)
    title = re.sub(r"<[^>]+>", "", h_match.group(1)).strip() if h_match else ""
    if not title:
        title = name.replace("_", " ").replace("-", " ").title()

    p_match = re.search(r"<p[^>]*>(.*?)</p>", html, re.IGNORECASE | re.DOTALL)
    desc = re.sub(r"<[^>]+>", "", p_match.group(1)).strip() if p_match else ""
    if not desc:
        desc = f"Experience excellence with {title}. Crafted with precision, passion, and modern design."
    return title, desc


def _has_word(text: str, *words: str) -> bool:
    for w in words:
        if " " in w:
            if re.search(r"\b" + re.escape(w) + r"\b", text):
                return True
        else:
            if re.search(r"\b" + re.escape(w) + r"[s]?\b", text):
                return True
    return False


def detect_archetype(name: str, title: str, desc: str) -> str:
    """Classifies the subject matter into a curated design archetype."""
    text = f"{name} {title} {desc}".lower()

    # 0.5 Energy Drinks, Performance Beverages & Pre-Workout
    if _has_word(text, "energy drink", "energy drinks", "energy-drink", "energy-drinks", "red bull", "monster", "predator", "celsius", "ghost energy", "reign", "c4", "rockstar", "prime drink", "caffeine drink", "energy formula", "sports drink", "pre-workout") or (("energy" in text or "caffeine" in text or "predator" in text) and any(w in text for w in ("drink", "drinks", "can", "cans", "beverage", "beverages", "formula", "sip", "fuel"))):
        return "energy_drinks"

    # 1. Fashion, Clothing & Denim (checked first so airport jeans becomes fashion)
    if _has_word(text, "jean", "jeans", "denim", "fashion", "apparel", "clothing", "wear", "boutique", "dress", "shoe", "attire", "jacket"):
        return "retail_fashion"

    # 2. Supercars, Hypercars & Exotic Motors (checked before auto mechanic repair)
    if _has_word(text, "supercar", "supercars", "hypercar", "hypercars", "exotic", "bugatti", "koenigsegg", "pagani", "ferrari", "lamborghini", "mclaren", "porsche", "rimac", "super car", "super cars", "hyper car", "hyper cars", "racecar", "racing", "apex", "speed"):
        return "hypercars"

    # 3. Automotive & Mechanics
    if _has_word(text, "auto", "car", "mechanic", "repair", "garage", "vehicle", "tire", "brake", "engine", "transmission", "oil change", "motor", "automotive", "towing"):
        return "automotive"

    # 3. Airport, Aviation & Flight Terminal
    if _has_word(text, "airport", "flight", "airline", "terminal", "aviation", "gate", "boarding", "aerospace", "hangar", "concourse", "runway"):
        return "airport_travel"

    # 4. Food, Restaurant & Artisanal Cafe
    if _has_word(text, "coffee", "cafe", "roaster", "espresso", "bakery", "restaurant", "food", "burger", "pizza", "diner", "bistro", "tea", "bar", "brewery", "grill", "pub", "taco", "sushi"):
        return "food_cafe"

    # 5. Healthcare & Medical Clinic
    if _has_word(text, "doctor", "clinic", "hospital", "dental", "dentist", "medical", "patient", "health", "healthcare", "therapy", "physician", "pharmacy", "cardiology"):
        return "medical_health"

    # 6. Real Estate & Architecture
    if _has_word(text, "real estate", "realtor", "property", "apartment", "villa", "realty", "broker", "mortgage", "condo", "estate"):
        return "real_estate"

    # 7. Creative Studio & Agency
    if _has_word(text, "agency", "studio", "marketing", "branding", "creative", "advertising", "media company"):
        return "agency_creative"

    # 8. Portfolio & Personal Developer/Designer
    if _has_word(text, "portfolio", "resume", "cv", "developer", "engineer", "designer", "photography", "freelance"):
        return "portfolio"

    # 9. Fitness & Gym
    if _has_word(text, "gym", "fitness", "workout", "crossfit", "yoga", "trainer", "exercise", "boxing", "pilates", "bodybuilding", "athletic"):
        return "fitness"

    # 10. General eCommerce Store
    if _has_word(text, "shop", "store", "commerce", "merch", "product", "retail"):
        return "ecommerce"

    # 11. Tech & SaaS Platform
    if _has_word(text, "tech", "saas", "ai", "cloud", "software", "startup", "crypto", "analytics", "dashboard", "bot", "platform", "api"):
        return "tech_saas"

    return "universal"


def elevate_site(name: str, html: str, css: str, js: str) -> tuple[str, str, str]:
    """Elevates minimal HTML/CSS into a complete, responsive, themed web application."""
    corrupted = is_corrupted_or_truncated(html) or is_corrupted_or_truncated(css)
    if corrupted:
        html = re.sub(r"\[\d+\s+characters.*?\]", "", html, flags=re.IGNORECASE)
        html = html.replace("... c=\"script.js\"></script>", "").strip()
    elif is_flagship_quality(html, css, js):
        if "<meta name=\"viewport\"" not in html and "<head>" in html:
            html = html.replace("<head>", '<head>\n  <meta name="viewport" content="width=device-width, initial-scale=1.0">', 1)
        return html, css, js

    title, desc = extract_title_and_desc(name, html)
    archetype = detect_archetype(name, title, desc)

    if archetype == "energy_drinks":
        from .energy_drinks import build_energy_drinks_site
        return build_energy_drinks_site(name, title, desc, js)
    elif archetype == "hypercars":
        from .hypercars import build_hypercars_site
        return build_hypercars_site(name, title, desc, js)
    elif archetype == "automotive":
        return _build_automotive(name, title, desc, js)
    elif archetype == "retail_fashion":
        return _build_fashion(name, title, desc, js)
    elif archetype == "airport_travel":
        return _build_airport(name, title, desc, js)
    elif archetype == "ecommerce":
        return _build_ecommerce(name, title, desc, js)
    else:
        # All other domains (culinary/cafe, health/medical, fitness, real estate, agency, tech/SaaS, space, gaming, fintech, etc.)
        # are synthesized by the flagship Universal Synthesizer with rich KPIs, interactive canvas, and zero alerts
        return _build_universal(name, title, desc, js)


def verify_site_bundle(site_dir) -> str:
    """Outcome verification for built websites (REO outcome verification engine)."""
    from pathlib import Path

    root = Path(site_dir)
    index = root / "index.html"
    if not index.exists():
        return "Verification failed: index.html missing."

    html_text = index.read_text(encoding="utf-8", errors="replace")
    css_path = root / "style.css"
    js_path = root / "script.js"
    css_text = css_path.read_text(encoding="utf-8", errors="replace") if css_path.exists() else ""
    js_text = js_path.read_text(encoding="utf-8", errors="replace") if js_path.exists() else ""

    issues: list[str] = []
    if "viewport" not in html_text.lower():
        issues.append("missing viewport meta")
    if "alert(" in html_text or "alert(" in js_text:
        issues.append("contains blocking alert()")
    if re.search(r"https?://(?:www\.)?(?:example\.com|via\.placeholder|placeholder\.com|dummyimage)", html_text, re.IGNORECASE):
        issues.append("contains placeholder image URL")
    for ref in re.findall(r'(?:href|src)=["\']([^"\']+)["\']', html_text, re.IGNORECASE):
        low_ref = ref.strip().lower()
        if not low_ref or low_ref.startswith(("http://", "https://", "data:", "#", "mailto:", "tel:", "//")):
            continue
        ref_clean = ref.split("?", 1)[0].split("#", 1)[0].lstrip("/")
        if ref_clean and not (root / ref_clean).exists():
            issues.append(f"missing local asset {ref_clean}")
    if not is_flagship_quality(html_text, css_text, js_text):
        issues.append("below flagship quality threshold")

    total_kb = round((len(html_text.encode("utf-8")) + len(css_text.encode("utf-8")) + len(js_text.encode("utf-8"))) / 1024, 1)
    if issues:
        return f"Verified with notes ({total_kb} KB): {', '.join(issues)}."
    return f"Verified flagship bundle ({total_kb} KB, responsive, zero alerts, zero broken placeholders)."


# ============================================================================
# ARCHETYPE 1: AUTOMOTIVE & VEHICLE REPAIR (DARK INDUSTRIAL & HIGH PERFORMANCE)
# ============================================================================
def _build_automotive(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    if not any(k in brand.lower() for k in ("auto", "garage", "motor", "repair")):
        brand = f"{brand} Auto Works"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Master Auto Diagnostics & Repair</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="top-announcement">
    <div class="container top-bar">
      <span>🚨 24/7 Emergency Roadside Hotline: <strong>(800) 555-APEX</strong></span>
      <span class="top-tag">ASE-Certified Master Technicians • Same-Day Turnaround</span>
    </div>
  </div>

  <nav class="navbar">
    <div class="container nav-box">
      <a href="#" class="brand-logo">
        <span class="logo-badge">⚡</span>
        <div class="brand-info">
          <span class="brand-title">{brand.upper()}</span>
          <span class="brand-sub">PRECISION AUTOMOTIVE GARAGE</span>
        </div>
      </a>
      <div class="nav-links">
        <a href="#services">Services</a>
        <a href="#estimator">Cost Estimator</a>
        <a href="#about">Our Technicians</a>
        <a href="#reviews">Reviews</a>
      </div>
      <button class="btn btn-primary" onclick="openBookingModal()">Book Appointment</button>
    </div>
  </nav>

  <header class="hero">
    <div class="container hero-grid">
      <div class="hero-text">
        <div class="badge-pill">
          <span class="badge-dot"></span>
          <span>FACTORY-CERTIFIED OEM DIAGNOSTICS</span>
        </div>
        <h1 class="hero-title">{title}</h1>
        <p class="hero-desc">{desc}</p>
        <div class="hero-actions">
          <a href="#estimator" class="btn btn-primary">Instant Service Quote 🔧</a>
          <button class="btn btn-secondary" onclick="openBookingModal()">Schedule Inspection</button>
        </div>
        <div class="trust-stats">
          <div class="stat-item"><span class="stat-num">25+</span><span class="stat-lbl">Years Experience</span></div>
          <div class="stat-sep"></div>
          <div class="stat-item"><span class="stat-num">10,000+</span><span class="stat-lbl">Engines Serviced</span></div>
          <div class="stat-sep"></div>
          <div class="stat-item"><span class="stat-num">24 Mo</span><span class="stat-lbl">Nationwide Warranty</span></div>
        </div>
      </div>

      <div class="hero-card" id="estimator">
        <div class="card-head">
          <span class="card-icon">⚡</span>
          <div>
            <h3>Interactive Service Estimator</h3>
            <p>Select your required repairs for an immediate estimate:</p>
          </div>
        </div>
        <div class="estimator-list">
          <label class="est-item">
            <input type="checkbox" class="est-check" value="89" onchange="calcEstimate()" checked>
            <div class="est-info">
              <span class="est-name">Computerized Engine Diagnostics</span>
              <span class="est-sub">Full OBD-II ECU health scan & code clearance</span>
            </div>
            <span class="est-price">$89</span>
          </label>
          <label class="est-item">
            <input type="checkbox" class="est-check" value="165" onchange="calcEstimate()">
            <div class="est-info">
              <span class="est-name">Ceramic Brake Pad & Rotor Service</span>
              <span class="est-sub">Dual axle inspection, premium friction pads</span>
            </div>
            <span class="est-price">$165</span>
          </label>
          <label class="est-item">
            <input type="checkbox" class="est-check" value="75" onchange="calcEstimate()">
            <div class="est-info">
              <span class="est-name">Full Synthetic Performance Oil Flush</span>
              <span class="est-sub">Liqui-Moly / Motul blend + OEM micro-filter</span>
            </div>
            <span class="est-price">$75</span>
          </label>
          <label class="est-item">
            <input type="checkbox" class="est-check" value="145" onchange="calcEstimate()">
            <div class="est-info">
              <span class="est-name">Transmission & Drivetrain Flush</span>
              <span class="est-sub">Fluid vacuum exchange & pressure testing</span>
            </div>
            <span class="est-price">$145</span>
          </label>
          <label class="est-item">
            <input type="checkbox" class="est-check" value="110" onchange="calcEstimate()">
            <div class="est-info">
              <span class="est-name">AC Climate & Evaporator Recharge</span>
              <span class="est-sub">R134a/R1234yf leak check & refrigerant refill</span>
            </div>
            <span class="est-price">$110</span>
          </label>
        </div>
        <div class="est-total-bar">
          <div class="total-lbl">ESTIMATED TOTAL:</div>
          <div class="total-val" id="est-total">$89.00</div>
        </div>
        <button class="btn btn-primary btn-block" onclick="openBookingModal()">Lock In This Price →</button>
      </div>
    </div>
  </header>

  <section class="section" id="services">
    <div class="container">
      <div class="section-header">
        <span class="section-tag">COMPREHENSIVE CAPABILITIES</span>
        <h2 class="section-title">Engineered For Reliability</h2>
        <p class="section-desc">From precision diagnostics to performance engine overhauls, our ASE Master Technicians treat every vehicle with uncompromising standards.</p>
      </div>
      <div class="services-grid">
        <div class="service-card">
          <div class="svc-icon">🏎️</div>
          <h3>Engine Diagnostics & Tuning</h3>
          <p>Cutting-edge digital oscilloscopes and factory telemetry to pinpoint misfires, sensors, and timing chains.</p>
          <span class="svc-badge">OEM LEVEL</span>
        </div>
        <div class="service-card">
          <div class="svc-icon">🛑</div>
          <h3>Brakes & Hydraulic Safety</h3>
          <p>Carbon-ceramic and performance slotted rotor installation, ABS module repairs, and fluid flush.</p>
          <span class="svc-badge">LIFETIME PADS</span>
        </div>
        <div class="service-card">
          <div class="svc-icon">⚙️</div>
          <h3>Transmission & Clutches</h3>
          <p>Manual gearbox rebuilds, automatic torque converter calibration, and dual-clutch DSG service.</p>
          <span class="svc-badge">WARRANTIED</span>
        </div>
        <div class="service-card">
          <div class="svc-icon">❄️</div>
          <h3>Climate & Thermal Control</h3>
          <p>Radiator core replacement, water pumps, heater cores, and precision refrigerant cycle recovery.</p>
          <span class="svc-badge">SAME-DAY</span>
        </div>
        <div class="service-card">
          <div class="svc-icon">🔋</div>
          <h3>Hybrid & EV High-Voltage</h3>
          <p>Inverter diagnostics, cell balancing, DC-DC converter repair, and regenerative brake calibration.</p>
          <span class="svc-badge">HV CERTIFIED</span>
        </div>
        <div class="service-card">
          <div class="svc-icon">🛞</div>
          <h3>Suspension & Alignment</h3>
          <p>Laser 3D wheel alignment, coilover dampening adjustments, ball joints, and steering racks.</p>
          <span class="svc-badge">LASER ACCURATE</span>
        </div>
      </div>
    </div>
  </section>

  <!-- Modal Booking Dialog -->
  <div class="modal-overlay" id="booking-modal" onclick="closeBookingModal(event)">
    <div class="modal-window">
      <div class="modal-head">
        <h3>Schedule Inspection & Service</h3>
        <button class="modal-close" onclick="closeBookingModal()">&times;</button>
      </div>
      <form class="booking-form" onsubmit="submitBooking(event)">
        <label>Your Name <input type="text" placeholder="John Doe" required></label>
        <label>Phone Number <input type="tel" placeholder="(555) 000-0000" required></label>
        <label>Vehicle Make, Model & Year <input type="text" placeholder="e.g. 2021 BMW M3 or 2018 Ford F-150" required></label>
        <label>Preferred Date <input type="date" required></label>
        <button type="submit" class="btn btn-primary btn-block">Confirm Appointment</button>
      </form>
    </div>
  </div>

  <footer class="footer">
    <div class="container footer-content">
      <p>&copy; 2026 {brand}. Built with Reo Autonomous Engine. All rights reserved.</p>
      <div class="footer-tags">
        <span>ISO-9001 Certified Garage</span>
        <span>EPA Clean Air Facility</span>
      </div>
    </div>
  </footer>
  <script src="script.js"></script>
</body>
</html>"""

    css = """/* Automotive Dark Industrial High-Performance Architecture */
:root {
  --bg: #07090e;
  --bg-surface: #0e121a;
  --bg-card: #141924;
  --accent: #ff6600;
  --accent-glow: rgba(255, 102, 0, 0.35);
  --accent-yellow: #f59e0b;
  --text: #f8fafc;
  --text-muted: #94a3b8;
  --border: rgba(255, 102, 0, 0.22);
  --border-subtle: rgba(255, 255, 255, 0.08);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Plus Jakarta Sans', sans-serif;
  line-height: 1.6;
}
.container { max-width: 1200px; margin: 0 auto; padding: 0 24px; }
.top-announcement {
  background: #111520;
  border-bottom: 1px solid var(--border-subtle);
  padding: 8px 0;
  font-size: 12px;
}
.top-bar {
  display: flex; justify-content: space-between; align-items: center;
}
.top-tag { color: var(--accent-yellow); font-weight: 600; }
.navbar {
  position: sticky; top: 0;
  background: rgba(7, 9, 14, 0.94);
  backdrop-filter: blur(16px);
  border-bottom: 1px solid var(--border);
  padding: 16px 0;
  z-index: 100;
}
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.brand-logo { display: flex; align-items: center; gap: 12px; text-decoration: none; }
.logo-badge {
  background: var(--accent);
  color: #000;
  font-size: 20px;
  width: 40px; height: 40px;
  border-radius: 8px;
  display: flex; align-items: center; justify-content: center;
  font-weight: 800;
}
.brand-title {
  font-family: 'Chakra Petch', sans-serif;
  font-size: 18px; font-weight: 700; color: #fff; letter-spacing: 0.06em;
  display: block;
}
.brand-sub { font-size: 10px; color: var(--accent-yellow); letter-spacing: 0.15em; font-weight: 700; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { color: var(--text-muted); text-decoration: none; font-size: 14px; font-weight: 600; transition: color 0.2s; }
.nav-links a:hover { color: var(--accent); }

.hero {
  padding: 80px 0 60px;
  background: radial-gradient(circle at 20% 20%, rgba(255, 102, 0, 0.08) 0%, transparent 60%);
}
.hero-grid { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 48px; align-items: center; }
.badge-pill {
  display: inline-flex; align-items: center; gap: 8px;
  background: rgba(255, 102, 0, 0.12);
  border: 1px solid var(--border);
  color: var(--accent);
  padding: 6px 14px; border-radius: 20px;
  font-size: 11px; font-weight: 800; letter-spacing: 0.08em;
  margin-bottom: 20px;
}
.badge-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }
.hero-title {
  font-family: 'Chakra Petch', sans-serif;
  font-size: clamp(34px, 4.5vw, 56px);
  font-weight: 700; line-height: 1.12; color: #fff;
  margin-bottom: 18px;
}
.hero-desc { font-size: 17px; color: var(--text-muted); margin-bottom: 30px; }
.hero-actions { display: flex; gap: 16px; margin-bottom: 40px; }
.btn {
  display: inline-flex; align-items: center; justify-content: center;
  padding: 12px 26px; border-radius: 8px;
  font-family: 'Chakra Petch', sans-serif;
  font-size: 14px; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.06em; text-decoration: none; cursor: pointer;
  border: none; transition: transform 0.2s, box-shadow 0.2s;
}
.btn-primary {
  background: var(--accent); color: #000;
  box-shadow: 0 4px 20px var(--accent-glow);
}
.btn-primary:hover { transform: translateY(-2px); box-shadow: 0 6px 24px rgba(255,102,0,0.5); }
.btn-secondary {
  background: rgba(255,255,255,0.04);
  border: 1px solid var(--border-subtle);
  color: #fff;
}
.btn-secondary:hover { border-color: var(--accent); color: var(--accent); }
.btn-block { width: 100%; }

.trust-stats { display: flex; align-items: center; gap: 24px; }
.stat-num { display: block; font-family: 'Chakra Petch', sans-serif; font-size: 26px; font-weight: 700; color: #fff; }
.stat-lbl { font-size: 12px; color: var(--text-muted); }
.stat-sep { width: 1px; height: 36px; background: var(--border-subtle); }

/* Estimator Card */
.hero-card {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 28px;
  box-shadow: 0 12px 40px rgba(0,0,0,0.6);
}
.card-head { display: flex; gap: 14px; margin-bottom: 20px; }
.card-icon { font-size: 28px; }
.card-head h3 { font-family: 'Chakra Petch', sans-serif; font-size: 18px; color: #fff; }
.card-head p { font-size: 13px; color: var(--text-muted); }
.estimator-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 20px; }
.est-item {
  display: flex; align-items: center; gap: 14px;
  background: rgba(255,255,255,0.03);
  border: 1px solid var(--border-subtle);
  padding: 12px 14px; border-radius: 10px;
  cursor: pointer; transition: background 0.2s, border-color 0.2s;
}
.est-item:hover { background: rgba(255,102,0,0.06); border-color: var(--border); }
.est-check { width: 18px; height: 18px; accent-color: var(--accent); cursor: pointer; }
.est-info { flex: 1; }
.est-name { display: block; font-size: 13px; font-weight: 700; color: #fff; }
.est-sub { display: block; font-size: 11px; color: var(--text-muted); }
.est-price { font-family: 'Chakra Petch', sans-serif; font-size: 15px; font-weight: 700; color: var(--accent-yellow); }
.est-total-bar {
  display: flex; justify-content: space-between; align-items: center;
  background: #090c12;
  border: 1px dashed var(--border);
  padding: 14px 18px; border-radius: 10px;
  margin-bottom: 18px;
}
.total-lbl { font-size: 12px; font-weight: 700; color: var(--text-muted); letter-spacing: 0.1em; }
.total-val { font-family: 'Chakra Petch', sans-serif; font-size: 26px; font-weight: 700; color: var(--accent); }

/* Services Section */
.section { padding: 90px 0; border-top: 1px solid var(--border-subtle); }
.section-header { text-align: center; max-width: 700px; margin: 0 auto 50px; }
.section-tag { font-family: 'Chakra Petch', sans-serif; font-size: 12px; font-weight: 700; color: var(--accent); letter-spacing: 0.18em; }
.section-title { font-family: 'Chakra Petch', sans-serif; font-size: 34px; color: #fff; margin: 8px 0 14px; }
.section-desc { font-size: 15px; color: var(--text-muted); }
.services-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 24px; }
.service-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: 14px; padding: 30px;
  position: relative; transition: transform 0.2s, border-color 0.2s;
}
.service-card:hover { transform: translateY(-4px); border-color: var(--border); }
.svc-icon { font-size: 32px; margin-bottom: 16px; }
.service-card h3 { font-family: 'Chakra Petch', sans-serif; font-size: 20px; color: #fff; margin-bottom: 10px; }
.service-card p { font-size: 14px; color: var(--text-muted); margin-bottom: 18px; }
.svc-badge {
  display: inline-block;
  background: rgba(245, 158, 11, 0.12);
  color: var(--accent-yellow);
  font-size: 10px; font-weight: 800; letter-spacing: 0.1em;
  padding: 4px 10px; border-radius: 4px;
}

/* Modal */
.modal-overlay {
  display: none; position: fixed; inset: 0;
  background: rgba(0,0,0,0.8); backdrop-filter: blur(8px);
  z-index: 1000; align-items: center; justify-content: center;
}
.modal-window {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-radius: 16px; padding: 32px;
  width: 90%; max-width: 480px;
}
.modal-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.modal-head h3 { font-family: 'Chakra Petch', sans-serif; font-size: 20px; color: #fff; }
.modal-close { background: none; border: none; font-size: 24px; color: var(--text-muted); cursor: pointer; }
.booking-form { display: flex; flex-direction: column; gap: 16px; }
.booking-form label { font-size: 13px; font-weight: 600; color: var(--text-muted); }
.booking-form input {
  width: 100%; margin-top: 6px; padding: 12px;
  background: #090c12; border: 1px solid var(--border-subtle);
  border-radius: 8px; color: #fff; font-size: 14px;
}
.booking-form input:focus { outline: none; border-color: var(--accent); }

.footer { border-top: 1px solid var(--border-subtle); padding: 32px 0; font-size: 13px; color: var(--text-muted); }
.footer-content { display: flex; justify-content: space-between; align-items: center; }
.footer-tags { display: flex; gap: 20px; font-size: 11px; text-transform: uppercase; }

@media (max-width: 860px) {
  .hero-grid { grid-template-columns: 1fr; }
  .top-bar { flex-direction: column; gap: 6px; text-align: center; }
}
"""

    js = """function calcEstimate() {
  const checks = document.querySelectorAll('.est-check');
  let sum = 0;
  checks.forEach(c => {
    if (c.checked) sum += parseFloat(c.value);
  });
  const el = document.getElementById('est-total');
  if (el) el.textContent = '$' + sum.toFixed(2);
}

function openBookingModal() {
  const m = document.getElementById('booking-modal');
  if (m) m.style.display = 'flex';
}

function closeBookingModal(e) {
  if (!e || e.target.id === 'booking-modal' || e.target.classList.contains('modal-close')) {
    const m = document.getElementById('booking-modal');
    if (m) m.style.display = 'none';
  }
}

function showToast(title, msg) {
  let toast = document.getElementById('app-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'app-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(15,23,42,0.95);border:1px solid var(--accent, #ff3300);box-shadow:0 8px 32px rgba(0,0,0,0.6);color:#fff;padding:12px 20px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:99999;backdrop-filter:blur(12px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<strong>${title}</strong><div style="font-size:11px;opacity:0.8;margin-top:2px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3200);
}

function submitBooking(e) {
  e.preventDefault();
  closeBookingModal();
  showToast('Inspection Confirmed', 'Our master technicians will contact you shortly.');
}
"""
    return html, css, js


# ============================================================================
# ARCHETYPE 2: FASHION & LUXURY RETAIL (AIRPORT JEANS, APPAREL, BOUTIQUES)
# ============================================================================
def _build_fashion(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    if not any(k in brand.lower() for k in ("jean", "denim", "boutique", "fashion", "apparel", "co")):
        brand = f"{brand} Denim Co."

    is_airport = "airport" in f"{name} {title} {desc}".lower()
    tagline = "TERMINAL 2 CONCOURSE • EXPRESS GATE PICKUP AVAILABLE" if is_airport else "HAND-CRAFTED SELVEDGE DENIM • WORLDWIDE SHIPPING"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Premium Denim & Runway Essentials</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;1,500&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="top-ticker">
    <div class="container ticker-flex">
      <span>✈️ {tagline}</span>
      <span class="currency-sel">CURRENCY: <strong>USD ($)</strong></span>
    </div>
  </div>

  <nav class="navbar">
    <div class="container nav-box">
      <div class="brand">
        <span class="brand-eyebrow">ESTABLISHED 2026</span>
        <a href="#" class="brand-name">{brand.upper()}</a>
      </div>
      <div class="nav-links">
        <a href="#collection">Collection</a>
        <a href="#story">The Fabric</a>
        <a href="#details">Fit Guide</a>
        <a href="#terminal">Store Location</a>
      </div>
      <div class="nav-cart">
        <button class="cart-btn" onclick="toggleCartDrawer()">
          <span>🛍️ Bag</span>
          <span class="cart-pill" id="cart-qty">0</span>
        </button>
      </div>
    </div>
  </nav>

  <header class="hero">
    <div class="container hero-content">
      <div class="hero-badge">TRAVEL-FLEX 4-WAY STRETCH SELVEDGE</div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">{desc}</p>
      <div class="hero-cta-group">
        <a href="#collection" class="btn btn-luxury">Shop Collection →</a>
        <button class="btn btn-ghost" onclick="toggleCartDrawer()">View Bag (<span id="btn-cart-num">0</span>)</button>
      </div>
      <div class="concourse-perk">
        <div class="perk-item"><strong>15 Min</strong><span>Express Gate Delivery</span></div>
        <div class="perk-sep"></div>
        <div class="perk-item"><strong>100%</strong><span>Japanese Kuroki Denim</span></div>
        <div class="perk-sep"></div>
        <div class="perk-item"><strong>Zero Wrinkle</strong><span>Flight-Ready Comfort</span></div>
      </div>
    </div>
  </header>

  <section class="section" id="collection">
    <div class="container">
      <div class="section-head">
        <span class="sec-tag">CURATED TRAVEL EDITIONS</span>
        <h2>Signature Denim Silhouettes</h2>
        <p>Engineered for high-altitude comfort, continuous transatlantic flights, and seamless transition from runway to boardroom.</p>
      </div>

      <div class="filter-pills">
        <button class="pill-btn active" onclick="filterItems('all')">All Fits</button>
        <button class="pill-btn" onclick="filterItems('slim')">Travel Slim</button>
        <button class="pill-btn" onclick="filterItems('straight')">Jetsetter Straight</button>
        <button class="pill-btn" onclick="filterItems('jacket')">Flight Outerwear</button>
      </div>

      <div class="product-grid">
        <article class="prod-card" data-cat="slim">
          <div class="prod-tag">BESTSELLER</div>
          <div class="prod-art">👖</div>
          <div class="prod-body">
            <h3>Terminal 2 Travel Slim</h3>
            <p>12.5oz Japanese stretch selvedge, reinforced gusset for cockpit & lounge comfort.</p>
            <div class="size-row">
              <span class="size-pill active">30</span>
              <span class="size-pill">32</span>
              <span class="size-pill">34</span>
              <span class="size-pill">36</span>
            </div>
            <div class="price-row">
              <span class="prod-price">$128.00</span>
              <button class="btn-add" onclick="addToBag('Terminal 2 Travel Slim', 128.00)">Add to Bag +</button>
            </div>
          </div>
        </article>

        <article class="prod-card" data-cat="straight">
          <div class="prod-tag">SIGNATURE</div>
          <div class="prod-art">👖</div>
          <div class="prod-body">
            <h3>Concourse Raw Straight</h3>
            <p>Unwashed deep indigo denim with copper hardware and hidden passport pocket.</p>
            <div class="size-row">
              <span class="size-pill">30</span>
              <span class="size-pill active">32</span>
              <span class="size-pill">34</span>
              <span class="size-pill">36</span>
            </div>
            <div class="price-row">
              <span class="prod-price">$148.00</span>
              <button class="btn-add" onclick="addToBag('Concourse Raw Straight', 148.00)">Add to Bag +</button>
            </div>
          </div>
        </article>

        <article class="prod-card" data-cat="jacket">
          <div class="prod-tag">LIMITED</div>
          <div class="prod-art">🧥</div>
          <div class="prod-body">
            <h3>Transatlantic Flight Jacket</h3>
            <p>Sherpa-lined denim trucker jacket with thermal insulation and boarding pass sleeve.</p>
            <div class="size-row">
              <span class="size-pill">S</span>
              <span class="size-pill active">M</span>
              <span class="size-pill">L</span>
              <span class="size-pill">XL</span>
            </div>
            <div class="price-row">
              <span class="prod-price">$185.00</span>
              <button class="btn-add" onclick="addToBag('Transatlantic Flight Jacket', 185.00)">Add to Bag +</button>
            </div>
          </div>
        </article>

        <article class="prod-card" data-cat="slim">
          <div class="prod-tag">NEW</div>
          <div class="prod-art">👖</div>
          <div class="prod-body">
            <h3>Midnight Black Jet Chino</h3>
            <p>Stain-repellent nanotech denim dyed with ultra-deep carbon black pigment.</p>
            <div class="size-row">
              <span class="size-pill">30</span>
              <span class="size-pill active">32</span>
              <span class="size-pill">34</span>
            </div>
            <div class="price-row">
              <span class="prod-price">$135.00</span>
              <button class="btn-add" onclick="addToBag('Midnight Black Jet Chino', 135.00)">Add to Bag +</button>
            </div>
          </div>
        </article>
      </div>
    </div>
  </section>

  <!-- Slide-out Shopping Bag Drawer -->
  <aside class="cart-drawer" id="cart-drawer">
    <div class="drawer-head">
      <h3>Your Travel Bag</h3>
      <button class="drawer-close" onclick="toggleCartDrawer()">&times;</button>
    </div>
    <div class="drawer-items" id="drawer-items">
      <p class="empty-msg">Your shopping bag is currently empty.</p>
    </div>
    <div class="drawer-foot">
      <div class="drawer-subtotal">
        <span>SUBTOTAL:</span>
        <strong id="drawer-total">$0.00</strong>
      </div>
      <button class="btn btn-luxury btn-block" onclick="checkout()">Proceed to Gate Checkout →</button>
    </div>
  </aside>

  <footer class="footer">
    <div class="container footer-box">
      <p>&copy; 2026 {brand}. Terminal Concourse & Global Duty-Free. All rights reserved.</p>
      <span>Tax-Free International Shipping Available</span>
    </div>
  </footer>
  <script src="script.js"></script>
</body>
</html>"""

    css = """/* Luxury Editorial Denim & Boutique Styling */
:root {
  --bg: #07080d;
  --bg-card: #10121a;
  --accent: #d4af37;
  --accent-gold: #e2b168;
  --accent-blue: #38bdf8;
  --text: #f8fafc;
  --text-muted: #94a3b8;
  --border: rgba(212, 175, 55, 0.25);
  --border-subtle: rgba(255, 255, 255, 0.08);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Plus Jakarta Sans', sans-serif;
  line-height: 1.6;
}
.container { max-width: 1200px; margin: 0 auto; padding: 0 24px; }
.top-ticker {
  background: #0d0f18;
  border-bottom: 1px solid var(--border-subtle);
  padding: 8px 0;
  font-size: 11px; letter-spacing: 0.1em;
}
.ticker-flex { display: flex; justify-content: space-between; align-items: center; }
.navbar {
  position: sticky; top: 0;
  background: rgba(7, 8, 13, 0.94);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
  padding: 18px 0;
  z-index: 90;
}
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.brand-eyebrow { display: block; font-size: 9px; letter-spacing: 0.2em; color: var(--accent-gold); }
.brand-name {
  font-family: 'Playfair Display', serif;
  font-size: 22px; font-weight: 700; color: #fff;
  text-decoration: none; letter-spacing: 0.04em;
}
.nav-links { display: flex; gap: 28px; }
.nav-links a { color: var(--text-muted); text-decoration: none; font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; }
.nav-links a:hover { color: var(--accent-gold); }
.cart-btn {
  background: rgba(212, 175, 55, 0.1);
  border: 1px solid var(--border);
  color: var(--accent-gold);
  padding: 8px 16px; border-radius: 20px;
  cursor: pointer; display: flex; align-items: center; gap: 8px;
  font-weight: 700; font-size: 13px;
}
.cart-pill {
  background: var(--accent-gold); color: #000;
  border-radius: 50%; width: 20px; height: 20px;
  display: flex; align-items: center; justify-content: center;
  font-size: 11px; font-weight: 800;
}

.hero {
  padding: 100px 0 80px;
  text-align: center;
  background: radial-gradient(circle at 50% 20%, #151a2d 0%, var(--bg) 70%);
}
.hero-content { max-width: 800px; margin: 0 auto; }
.hero-badge {
  display: inline-block;
  background: rgba(212, 175, 55, 0.1);
  border: 1px solid var(--border);
  color: var(--accent-gold);
  padding: 6px 16px; border-radius: 20px;
  font-size: 11px; font-weight: 700; letter-spacing: 0.12em;
  margin-bottom: 24px;
}
.hero-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(38px, 5.5vw, 68px);
  font-weight: 700; line-height: 1.15; color: #fff;
  margin-bottom: 20px;
}
.hero-desc { font-size: 18px; color: var(--text-muted); margin-bottom: 36px; }
.hero-cta-group { display: flex; justify-content: center; gap: 16px; margin-bottom: 50px; }
.btn {
  padding: 13px 30px; border-radius: 6px;
  font-size: 13px; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.1em; text-decoration: none; cursor: pointer; border: none;
}
.btn-luxury { background: var(--accent-gold); color: #07080d; }
.btn-ghost { background: transparent; border: 1px solid var(--border-subtle); color: #fff; }
.btn-ghost:hover { border-color: var(--accent-gold); color: var(--accent-gold); }
.btn-block { width: 100%; }

.concourse-perk { display: flex; justify-content: center; align-items: center; gap: 30px; }
.perk-item strong { display: block; font-size: 20px; color: #fff; font-family: 'Playfair Display', serif; }
.perk-item span { font-size: 12px; color: var(--text-muted); }
.perk-sep { width: 1px; height: 32px; background: var(--border-subtle); }

/* Products Grid */
.section { padding: 90px 0; border-top: 1px solid var(--border-subtle); }
.section-head { text-align: center; max-width: 680px; margin: 0 auto 40px; }
.sec-tag { font-size: 11px; color: var(--accent-gold); letter-spacing: 0.16em; font-weight: 700; }
.section-head h2 { font-family: 'Playfair Display', serif; font-size: 36px; color: #fff; margin: 8px 0; }
.section-head p { font-size: 15px; color: var(--text-muted); }

.filter-pills { display: flex; justify-content: center; gap: 10px; margin-bottom: 40px; }
.pill-btn {
  background: transparent; border: 1px solid var(--border-subtle);
  color: var(--text-muted); padding: 8px 18px; border-radius: 20px;
  font-size: 12px; font-weight: 600; cursor: pointer;
}
.pill-btn.active, .pill-btn:hover { background: var(--accent-gold); color: #000; border-color: var(--accent-gold); }

.product-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 28px; }
.prod-card {
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
  border-radius: 12px; padding: 24px; position: relative;
  transition: transform 0.2s, border-color 0.2s;
}
.prod-card:hover { transform: translateY(-4px); border-color: var(--border); }
.prod-tag {
  position: absolute; top: 16px; right: 16px;
  background: rgba(212, 175, 55, 0.15); color: var(--accent-gold);
  font-size: 9px; font-weight: 800; letter-spacing: 0.1em;
  padding: 3px 8px; border-radius: 4px;
}
.prod-art { font-size: 60px; text-align: center; margin: 20px 0; }
.prod-body h3 { font-family: 'Playfair Display', serif; font-size: 20px; color: #fff; margin-bottom: 8px; }
.prod-body p { font-size: 13px; color: var(--text-muted); margin-bottom: 16px; }
.size-row { display: flex; gap: 8px; margin-bottom: 18px; }
.size-pill {
  width: 32px; height: 32px; border: 1px solid var(--border-subtle);
  display: flex; align-items: center; justify-content: center;
  font-size: 11px; font-weight: 700; border-radius: 4px; color: var(--text-muted); cursor: pointer;
}
.size-pill.active { border-color: var(--accent-gold); color: var(--accent-gold); }
.price-row { display: flex; justify-content: space-between; align-items: center; }
.prod-price { font-size: 18px; font-weight: 700; color: #fff; }
.btn-add {
  background: var(--accent-gold); color: #000;
  border: none; padding: 8px 16px; border-radius: 4px;
  font-size: 12px; font-weight: 700; cursor: pointer;
}

/* Cart Drawer */
.cart-drawer {
  position: fixed; top: 0; right: -420px; width: 400px; height: 100vh;
  background: #0b0d14; border-left: 1px solid var(--border);
  box-shadow: -10px 0 30px rgba(0,0,0,0.8);
  display: flex; flex-direction: column;
  z-index: 1000; transition: right 0.3s ease;
}
.cart-drawer.open { right: 0; }
.drawer-head { display: flex; justify-content: space-between; align-items: center; padding: 24px; border-bottom: 1px solid var(--border-subtle); }
.drawer-head h3 { font-family: 'Playfair Display', serif; font-size: 20px; color: #fff; }
.drawer-close { background: none; border: none; font-size: 28px; color: var(--text-muted); cursor: pointer; }
.drawer-items { flex: 1; overflow-y: auto; padding: 24px; }
.empty-msg { font-size: 14px; color: var(--text-muted); text-align: center; margin-top: 40px; }
.drawer-foot { padding: 24px; border-top: 1px solid var(--border-subtle); background: #07080d; }
.drawer-subtotal { display: flex; justify-content: space-between; margin-bottom: 16px; font-size: 15px; }

.footer { border-top: 1px solid var(--border-subtle); padding: 30px 0; font-size: 13px; color: var(--text-muted); }
.footer-box { display: flex; justify-content: space-between; }
"""

    js = """let bag = [];

function addToBag(title, price) {
  bag.push({ title, price });
  updateBagUI();
  toggleCartDrawer(true);
}

function updateBagUI() {
  const qty = bag.length;
  document.getElementById('cart-qty').textContent = qty;
  const btnNum = document.getElementById('btn-cart-num');
  if (btnNum) btnNum.textContent = qty;

  const list = document.getElementById('drawer-items');
  if (!list) return;

  if (bag.length === 0) {
    list.innerHTML = '<p class="empty-msg">Your shopping bag is currently empty.</p>';
    document.getElementById('drawer-total').textContent = '$0.00';
    return;
  }

  let total = 0;
  let html = '';
  bag.forEach((item, idx) => {
    total += item.price;
    html += `<div style="display:flex; justify-content:space-between; margin-bottom:12px; padding-bottom:12px; border-bottom:1px solid rgba(255,255,255,0.06); font-size:13px;">
      <div><strong>${item.title}</strong><div style="color:#94a3b8;">Gate pickup ready</div></div>
      <div style="color:#e2b168; font-weight:700;">$${item.price.toFixed(2)}</div>
    </div>`;
  });
  list.innerHTML = html;
  document.getElementById('drawer-total').textContent = '$' + total.toFixed(2);
}

function toggleCartDrawer(forceOpen) {
  const drawer = document.getElementById('cart-drawer');
  if (!drawer) return;
  if (forceOpen === true) {
    drawer.classList.add('open');
  } else {
    drawer.classList.toggle('open');
  }
}

function filterItems(category) {
  document.querySelectorAll('.pill-btn').forEach(btn => btn.classList.remove('active'));
  event.target.classList.add('active');
  const cards = document.querySelectorAll('.prod-card');
  cards.forEach(card => {
    if (category === 'all' || card.dataset.cat === category) {
      card.style.display = 'block';
    } else {
      card.style.display = 'none';
    }
  });
}

function showToast(title, msg) {
  let toast = document.getElementById('app-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'app-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(15,23,42,0.95);border:1px solid var(--accent, #c9a96e);box-shadow:0 8px 32px rgba(0,0,0,0.6);color:#fff;padding:12px 20px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:99999;backdrop-filter:blur(12px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<strong>${title}</strong><div style="font-size:11px;opacity:0.8;margin-top:2px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3200);
}

function checkout() {
  if (bag.length === 0) {
    showToast('Travel Bag Empty', 'Please add items to your bag before proceeding to checkout.');
    return;
  }
  showToast('Order Confirmed', 'Your order is being prepared for express delivery to your departure gate.');
  bag = [];
  updateBagUI();
  toggleCartDrawer(false);
}
"""
    return html, css, js


# ============================================================================
# ARCHETYPE 3: AIRPORT, AVIATION & PASSENGER TERMINAL
# ============================================================================
def _build_airport(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    if not any(k in brand.lower() for k in ("airport", "terminal", "air", "aviation", "flight")):
        brand = f"{brand} International Airport"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Flight Information & Passenger Terminal</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="top-status-bar">
    <div class="container status-flex">
      <span>🌐 LOCAL TIME: <strong>14:20 GMT+1</strong> • WEATHER: <strong>72°F / 22°C CLEAR</strong></span>
      <span class="sec-status">SECURITY WAIT TIMES: <strong>TERMINAL 1: 4 MIN | TERMINAL 2: 6 MIN</strong></span>
    </div>
  </div>

  <nav class="navbar">
    <div class="container nav-box">
      <div class="logo-group">
        <span class="logo-plane">✈️</span>
        <div class="logo-meta">
          <span class="logo-title">{brand.upper()}</span>
          <span class="logo-sub">GLOBAL PASSENGER HUB</span>
        </div>
      </div>
      <div class="nav-links">
        <a href="#flights" class="active">Live Flights</a>
        <a href="#terminal">Terminal Concourse</a>
        <a href="#shops">Duty-Free & Retail</a>
        <a href="#transit">Parking & Transit</a>
      </div>
      <button class="btn btn-primary" onclick="searchFlight()">Check My Flight</button>
    </div>
  </nav>

  <header class="hero">
    <div class="container">
      <div class="hero-badge">LIVE AIR TRAFFIC TELEMETRY</div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">{desc}</p>
      <div class="flight-search-bar">
        <input type="text" id="flight-input" placeholder="Enter Flight Number (e.g. AA-204, DL-819) or City..." onkeyup="filterFlights()">
        <button class="btn btn-primary" onclick="filterFlights()">Track Flight</button>
      </div>
    </div>
  </header>

  <section class="section" id="flights">
    <div class="container">
      <div class="section-head">
        <span class="sec-tag">REAL-TIME DEPARTURE SCHEDULE</span>
        <h2>Terminal Departures & Boarding Gates</h2>
        <p>Live synchronized schedules for international and domestic operations.</p>
      </div>

      <div class="flight-board">
        <div class="board-header">
          <span>FLIGHT</span>
          <span>DESTINATION</span>
          <span>SCHEDULED</span>
          <span>GATE</span>
          <span>STATUS</span>
        </div>
        <div class="board-rows" id="board-rows">
          <div class="flight-row">
            <span class="fl-code">DL-482</span>
            <span class="fl-dest">Tokyo Haneda (HND)</span>
            <span class="fl-time">14:35</span>
            <span class="fl-gate">B14</span>
            <span class="fl-status boarding">BOARDING</span>
          </div>
          <div class="flight-row">
            <span class="fl-code">AA-109</span>
            <span class="fl-dest">London Heathrow (LHR)</span>
            <span class="fl-time">15:10</span>
            <span class="fl-gate">A08</span>
            <span class="fl-status ontime">ON TIME</span>
          </div>
          <div class="flight-row">
            <span class="fl-code">AF-022</span>
            <span class="fl-dest">Paris Charles de Gaulle (CDG)</span>
            <span class="fl-time">15:40</span>
            <span class="fl-gate">C04</span>
            <span class="fl-status ontime">ON TIME</span>
          </div>
          <div class="flight-row">
            <span class="fl-code">UA-881</span>
            <span class="fl-dest">Singapore Changi (SIN)</span>
            <span class="fl-time">16:15</span>
            <span class="fl-gate">B22</span>
            <span class="fl-status scheduled">SCHEDULED</span>
          </div>
          <div class="flight-row">
            <span class="fl-code">LH-450</span>
            <span class="fl-dest">Frankfurt Main (FRA)</span>
            <span class="fl-time">16:45</span>
            <span class="fl-gate">A12</span>
            <span class="fl-status gateopen">GATE OPEN</span>
          </div>
          <div class="flight-row">
            <span class="fl-code">EK-202</span>
            <span class="fl-dest">Dubai International (DXB)</span>
            <span class="fl-time">17:20</span>
            <span class="fl-gate">C18</span>
            <span class="fl-status scheduled">SCHEDULED</span>
          </div>
        </div>
      </div>
    </div>
  </section>

  <section class="section sec-concourse" id="terminal">
    <div class="container">
      <div class="section-head">
        <span class="sec-tag">PASSENGER SERVICES</span>
        <h2>World-Class Airport Amenities</h2>
        <p>Explore luxury retail, premium lounges, and seamless terminal transit before you board.</p>
      </div>
      <div class="amenity-grid">
        <div class="amenity-card">
          <div class="amenity-icon">🛍️</div>
          <h3>Duty-Free Luxury Concourse</h3>
          <p>Over 80 designer shops including premium denim boutiques, high-end perfumery, and Swiss watches.</p>
        </div>
        <div class="amenity-card">
          <div class="amenity-icon">🍸</div>
          <h3>Sky Club & VIP Lounges</h3>
          <p>Private sleeping suites, shower pods, gourmet dining, and panoramic runway observation decks.</p>
        </div>
        <div class="amenity-card">
          <div class="amenity-icon">🛄</div>
          <h3>Express Baggage Check-In</h3>
          <p>Automated biometrics and automated baggage drops designed for zero-queue passenger flow.</p>
        </div>
      </div>
    </div>
  </section>

  <footer class="footer">
    <div class="container footer-box">
      <p>&copy; 2026 {brand}. International Airport Authority. All rights reserved.</p>
      <span>FAA & ICAO Certified Concourse</span>
    </div>
  </footer>
  <script src="script.js"></script>
</body>
</html>"""

    css = """/* Aerospace Dark Navy & Aviation Styling */
:root {
  --bg: #030712;
  --bg-card: #0b1329;
  --accent: #38bdf8;
  --accent-amber: #f59e0b;
  --accent-green: #10b981;
  --text: #f8fafc;
  --text-muted: #94a3b8;
  --border: rgba(56, 189, 248, 0.22);
  --border-subtle: rgba(255, 255, 255, 0.08);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Plus Jakarta Sans', sans-serif;
  line-height: 1.6;
}
.container { max-width: 1200px; margin: 0 auto; padding: 0 24px; }
.top-status-bar {
  background: #090e1d;
  border-bottom: 1px solid var(--border-subtle);
  padding: 8px 0;
  font-size: 11px;
}
.status-flex { display: flex; justify-content: space-between; align-items: center; }
.sec-status strong { color: var(--accent-green); }
.navbar {
  position: sticky; top: 0;
  background: rgba(3, 7, 18, 0.94);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
  padding: 16px 0;
  z-index: 100;
}
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.logo-group { display: flex; align-items: center; gap: 12px; }
.logo-plane { font-size: 26px; }
.logo-title {
  font-family: 'Space Grotesk', sans-serif;
  font-size: 18px; font-weight: 700; color: #fff; display: block;
}
.logo-sub { font-size: 10px; color: var(--accent); letter-spacing: 0.15em; font-weight: 700; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { color: var(--text-muted); text-decoration: none; font-size: 13px; font-weight: 600; }
.nav-links a:hover, .nav-links a.active { color: var(--accent); }
.btn {
  padding: 11px 22px; border-radius: 8px;
  font-size: 13px; font-weight: 700; text-decoration: none; cursor: pointer; border: none;
}
.btn-primary { background: var(--accent); color: #030712; }

.hero {
  padding: 80px 0 60px;
  text-align: center;
  background: radial-gradient(circle at 50% 20%, #0d1e3d 0%, var(--bg) 75%);
}
.hero-badge {
  display: inline-block;
  background: rgba(56, 189, 248, 0.1);
  border: 1px solid var(--border);
  color: var(--accent);
  padding: 6px 16px; border-radius: 20px;
  font-size: 11px; font-weight: 700; letter-spacing: 0.1em;
  margin-bottom: 20px;
}
.hero-title {
  font-family: 'Space Grotesk', sans-serif;
  font-size: clamp(34px, 5vw, 60px);
  font-weight: 700; color: #fff; margin-bottom: 16px;
}
.hero-desc { font-size: 17px; color: var(--text-muted); max-width: 700px; margin: 0 auto 36px; }

.flight-search-bar {
  display: flex; justify-content: center; max-width: 620px; margin: 0 auto;
  gap: 10px; background: rgba(11, 19, 41, 0.8);
  border: 1px solid var(--border);
  padding: 8px; border-radius: 12px;
}
.flight-search-bar input {
  flex: 1; background: transparent; border: none;
  padding: 10px 16px; color: #fff; font-size: 14px;
}
.flight-search-bar input:focus { outline: none; }

/* Flight Board */
.section { padding: 80px 0; }
.section-head { text-align: center; max-width: 680px; margin: 0 auto 40px; }
.sec-tag { font-size: 11px; color: var(--accent); letter-spacing: 0.16em; font-weight: 700; }
.section-head h2 { font-family: 'Space Grotesk', sans-serif; font-size: 34px; color: #fff; margin: 8px 0; }
.section-head p { font-size: 15px; color: var(--text-muted); }

.flight-board {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 14px; overflow: hidden;
  box-shadow: 0 10px 30px rgba(0,0,0,0.5);
}
.board-header {
  display: grid; grid-template-columns: 1.2fr 2.5fr 1fr 1fr 1.5fr;
  padding: 16px 24px; background: #070d1a;
  border-bottom: 1px solid var(--border);
  font-size: 11px; font-weight: 700; color: var(--accent); letter-spacing: 0.1em;
}
.flight-row {
  display: grid; grid-template-columns: 1.2fr 2.5fr 1fr 1fr 1.5fr;
  padding: 16px 24px; border-bottom: 1px solid var(--border-subtle);
  align-items: center; font-size: 14px;
  transition: background 0.2s;
}
.flight-row:hover { background: rgba(56, 189, 248, 0.05); }
.fl-code { font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: #fff; }
.fl-dest { color: var(--text); font-weight: 500; }
.fl-time { color: var(--text-muted); }
.fl-gate { font-family: 'Space Grotesk', sans-serif; font-weight: 700; color: var(--accent); }
.fl-status {
  display: inline-block; padding: 4px 10px; border-radius: 4px;
  font-size: 11px; font-weight: 800; letter-spacing: 0.06em;
  text-align: center; width: fit-content;
}
.fl-status.boarding { background: rgba(245, 158, 11, 0.2); color: var(--accent-amber); }
.fl-status.ontime { background: rgba(16, 185, 129, 0.2); color: var(--accent-green); }
.fl-status.gateopen { background: rgba(56, 189, 248, 0.2); color: var(--accent); }
.fl-status.scheduled { background: rgba(255, 255, 255, 0.08); color: var(--text-muted); }

/* Amenities */
.sec-concourse { border-top: 1px solid var(--border-subtle); }
.amenity-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 24px; }
.amenity-card {
  background: var(--bg-card);
  border: 1px solid var(--border-subtle);
  border-radius: 14px; padding: 30px;
  transition: transform 0.2s, border-color 0.2s;
}
.amenity-card:hover { transform: translateY(-4px); border-color: var(--border); }
.amenity-icon { font-size: 32px; margin-bottom: 16px; }
.amenity-card h3 { font-family: 'Space Grotesk', sans-serif; font-size: 18px; color: #fff; margin-bottom: 10px; }
.amenity-card p { font-size: 14px; color: var(--text-muted); }

.footer { border-top: 1px solid var(--border-subtle); padding: 30px 0; font-size: 13px; color: var(--text-muted); }
.footer-box { display: flex; justify-content: space-between; }
"""

    js = """function filterFlights() {
  const query = (document.getElementById('flight-input').value || '').toLowerCase().trim();
  const rows = document.querySelectorAll('.flight-row');
  rows.forEach(r => {
    const text = r.textContent.toLowerCase();
    if (!query || text.includes(query)) {
      r.style.display = 'grid';
    } else {
      r.style.display = 'none';
    }
  });
}

function searchFlight() {
  const input = document.getElementById('flight-input');
  if (input) {
    input.scrollIntoView({ behavior: 'smooth' });
    input.focus();
  }
}
"""
    return html, css, js


# ============================================================================
# ARCHETYPE 4: HEALTHCARE & MEDICAL CLINIC
# ============================================================================
def _build_medical(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Compassionate Patient Care</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="top-care-bar">
    <div class="container top-care-flex">
      <span>🏥 24/7 Urgent Medical Line: <strong>(800) 555-CARE</strong></span>
      <span>Board-Certified Physicians • HIPAA Compliant Patient Portal</span>
    </div>
  </div>

  <nav class="navbar">
    <div class="container nav-box">
      <div class="brand">
        <span class="cross">✚</span>
        <div>
          <span class="brand-title">{brand.upper()}</span>
          <span class="brand-sub">HEALTHCARE & SPECIALTY CLINIC</span>
        </div>
      </div>
      <div class="nav-links">
        <a href="#services">Departments</a>
        <a href="#doctors">Physicians</a>
        <a href="#portal">Patient Portal</a>
      </div>
      <button class="btn btn-primary" onclick="showToast('Consultation Desk', 'Connecting to clinical coordinator...')">Schedule Consultation</button>
    </div>
  </nav>

  <header class="hero">
    <div class="container hero-box">
      <div class="badge">EVIDENCE-BASED MEDICAL EXCELLENCE</div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">{desc}</p>
      <div class="cta-row">
        <button class="btn btn-primary" onclick="showToast('Appointment Request Logged', 'A clinical coordinator will contact you shortly.')">Book an Appointment →</button>
        <button class="btn btn-outline" onclick="showToast('Emergency Dispatch', 'Routing to 24/7 helpline: 1-800-MED-CARE')">Emergency Hotline</button>
      </div>
    </div>
  </header>

  <section class="section" id="services">
    <div class="container">
      <div class="sec-head">
        <h2>Specialized Clinical Departments</h2>
        <p>Comprehensive outpatient diagnostics and treatment backed by leading medical technologies.</p>
      </div>
      <div class="grid">
        <div class="card"><div class="icon">🩺</div><h3>Primary & Preventive Care</h3><p>Annual health evaluations, chronic condition management, and immunization protocols.</p></div>
        <div class="card"><div class="icon">❤️</div><h3>Cardiology & Vascular Health</h3><p>Advanced echocardiography, stress testing, and preventive heart health therapies.</p></div>
        <div class="card"><div class="icon">🦷</div><h3>Advanced Dental & Maxillofacial</h3><p>Comprehensive restorative dentistry, cosmetic veneers, and periodontal maintenance.</p></div>
        <div class="card"><div class="icon">🧪</div><h3>Diagnostic Laboratory</h3><p>Full-panel bloodwork, molecular pathology, and same-day digital imaging scans.</p></div>
      </div>
    </div>
  </section>

  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. All rights reserved.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""

    css = """/* Medical & Clinical Architecture */
:root {
  --bg: #060e1a; --card: #0e1a2d; --accent: #06b6d4; --accent-hover: #0891b2;
  --text: #f8fafc; --muted: #94a3b8; --border: rgba(6, 182, 212, 0.22);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.top-care-bar { background: #0b1526; border-bottom: 1px solid rgba(255,255,255,0.06); padding: 8px 0; font-size: 11px; color: var(--muted); }
.top-care-flex { display: flex; justify-content: space-between; }
.navbar { padding: 16px 0; border-bottom: 1px solid var(--border); background: rgba(6, 14, 26, 0.94); backdrop-filter: blur(14px); position: sticky; top: 0; }
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.brand { display: flex; align-items: center; gap: 10px; }
.cross { color: var(--accent); font-size: 24px; font-weight: 800; }
.brand-title { font-size: 18px; font-weight: 800; color: #fff; display: block; }
.brand-sub { font-size: 10px; color: var(--accent); font-weight: 700; letter-spacing: 0.12em; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; font-weight: 600; }
.nav-links a:hover { color: var(--accent); }
.btn { padding: 11px 22px; border-radius: 8px; font-size: 13px; font-weight: 700; cursor: pointer; border: none; }
.btn-primary { background: var(--accent); color: #060e1a; }
.btn-outline { background: transparent; border: 1px solid var(--border); color: #fff; }
.hero { text-align: center; padding: 90px 0 70px; background: radial-gradient(circle at 50% 20%, #11253d 0%, var(--bg) 70%); }
.badge { display: inline-block; background: rgba(6,182,212,0.1); border: 1px solid var(--border); color: var(--accent); padding: 4px 14px; border-radius: 12px; font-size: 11px; font-weight: 700; margin-bottom: 20px; }
.hero-title { font-size: clamp(32px, 5vw, 56px); font-weight: 800; color: #fff; margin-bottom: 16px; }
.hero-desc { font-size: 17px; color: var(--muted); max-width: 640px; margin: 0 auto 32px; }
.cta-row { display: flex; justify-content: center; gap: 14px; }
.section { padding: 80px 0; }
.sec-head { text-align: center; margin-bottom: 40px; }
.sec-head h2 { font-size: 32px; color: #fff; margin-bottom: 10px; }
.sec-head p { font-size: 15px; color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 24px; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 26px; }
.icon { font-size: 32px; margin-bottom: 14px; }
.card h3 { font-size: 18px; color: #fff; margin-bottom: 8px; }
.card p { font-size: 13px; color: var(--muted); }
.footer { border-top: 1px solid rgba(255,255,255,0.06); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('med-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'med-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(12,24,36,0.96);border:1px solid #00f0ff;box-shadow:0 8px 32px rgba(0,240,255,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#00f0ff">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 5: REAL ESTATE & LUXURY PROPERTIES
# ============================================================================
def _build_real_estate(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Architectural Properties & Luxury Estates</title>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar">
    <div class="container nav-box">
      <div class="logo">🏛️ {brand.upper()} ESTATES</div>
      <div class="nav-links">
        <a href="#properties">Portfolio</a>
        <a href="#calculator">Mortgage Estimator</a>
        <a href="#about">Private Advisory</a>
      </div>
      <button class="btn btn-gold" onclick="showToast('Private Portfolio', 'Accessing unlisted architectural sanctuaries...')">Schedule Private Tour</button>
    </div>
  </nav>

  <header class="hero">
    <div class="container hero-content">
      <div class="badge">CURATED ARCHITECTURAL SANCTUARIES</div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">{desc}</p>
    </div>
  </header>

  <section class="section" id="properties">
    <div class="container">
      <div class="sec-head">
        <h2>Prime Metropolitan & Coastal Residences</h2>
        <p>Unmatched architectural pedigree, panoramic exposures, and private grounds.</p>
      </div>
      <div class="grid">
        <div class="prop-card">
          <div class="prop-art">🏙️</div>
          <div class="prop-body">
            <span class="prop-price">$4,850,000</span>
            <h3>The Horizon Sky Penthouse</h3>
            <p>4 Beds • 4.5 Baths • 5,200 Sq Ft • Private Rooftop Terrace</p>
            <button class="btn btn-sm" onclick="showToast('Private Tour Booked', 'An estate advisor will confirm your private showing.')">Inquire Details</button>
          </div>
        </div>
        <div class="prop-card">
          <div class="prop-art">🌊</div>
          <div class="prop-body">
            <span class="prop-price">$7,200,000</span>
            <h3>Coastal Glass Villa</h3>
            <p>5 Beds • 6 Baths • 7,400 Sq Ft • Direct Private Beach Access</p>
            <button class="btn btn-sm" onclick="showToast('Private Tour Booked', 'An estate advisor will confirm your private showing.')">Inquire Details</button>
          </div>
        </div>
      </div>
    </div>
  </section>

  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. All rights reserved.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""

    css = """/* Real Estate Luxury Architecture */
:root { --bg: #090a0f; --card: #12141c; --gold: #d4af37; --text: #f8fafc; --muted: #94a3b8; --border: rgba(212,175,55,0.22); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.navbar { padding: 18px 0; border-bottom: 1px solid var(--border); background: rgba(9, 10, 15, 0.94); position: sticky; top: 0; }
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.logo { font-family: 'Playfair Display', serif; font-size: 18px; font-weight: 700; color: #fff; letter-spacing: 0.05em; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; }
.nav-links a:hover { color: var(--gold); }
.btn { padding: 10px 20px; border-radius: 6px; font-size: 12px; font-weight: 700; text-transform: uppercase; cursor: pointer; border: none; }
.btn-gold { background: var(--gold); color: #000; }
.btn-sm { width: 100%; margin-top: 12px; background: transparent; border: 1px solid var(--border); color: var(--gold); }
.btn-sm:hover { background: var(--gold); color: #000; }
.hero { text-align: center; padding: 100px 0 80px; background: radial-gradient(circle at 50% 20%, #171b28 0%, var(--bg) 75%); }
.badge { display: inline-block; background: rgba(212,175,55,0.1); border: 1px solid var(--border); color: var(--gold); padding: 5px 14px; border-radius: 20px; font-size: 10px; font-weight: 700; margin-bottom: 20px; letter-spacing: 0.1em; }
.hero-title { font-family: 'Playfair Display', serif; font-size: clamp(34px, 5vw, 60px); color: #fff; margin-bottom: 16px; }
.hero-desc { font-size: 17px; color: var(--muted); max-width: 660px; margin: 0 auto; }
.section { padding: 80px 0; }
.sec-head { text-align: center; margin-bottom: 40px; }
.sec-head h2 { font-family: 'Playfair Display', serif; font-size: 32px; color: #fff; margin-bottom: 8px; }
.sec-head p { font-size: 14px; color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 24px; }
.prop-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
.prop-art { font-size: 64px; text-align: center; padding: 40px 0; background: #0c0e15; }
.prop-body { padding: 24px; }
.prop-price { font-size: 22px; font-weight: 800; color: var(--gold); display: block; margin-bottom: 8px; }
.prop-body h3 { font-family: 'Playfair Display', serif; font-size: 20px; color: #fff; margin-bottom: 6px; }
.prop-body p { font-size: 13px; color: var(--muted); }
.footer { border-top: 1px solid rgba(255,255,255,0.06); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('estate-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'estate-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(20,18,16,0.96);border:1px solid #d4af37;box-shadow:0 8px 32px rgba(212,175,55,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#d4af37">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 6: CREATIVE AGENCY & DIGITAL STUDIO
# ============================================================================
def _build_agency(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | Digital Product & Creative Engineering</title>
  <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar"><div class="container nav-box"><div class="logo">⚡ {brand.upper()} STUDIO</div><div class="nav-links"><a href="#work">Work</a><a href="#services">Services</a></div><button class="btn btn-accent" onclick="showToast('Project Studio', 'Opening discovery briefing...')">Start a Project</button></div></nav>
  <header class="hero"><div class="container"><div class="badge">WE ENGINEER DIGITAL EXPERIENCES</div><h1 class="hero-title">{title}</h1><p class="hero-desc">{desc}</p></div></header>
  <section class="section" id="work">
    <div class="container grid">
      <div class="card"><h3>Digital Platform Architecture</h3><p>High-conversion web applications, custom design systems, and real-time backend integrations.</p></div>
      <div class="card"><h3>Generative Brand Identity</h3><p>Dynamic typography, interactive 3D assets, and cohesive visual identities that dominate markets.</p></div>
    </div>
  </section>
  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. All rights reserved.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""
    css = """/* Creative Agency Neo-Brutalist Architecture */
:root { --bg: #050508; --card: #0d0d15; --accent: #8b5cf6; --text: #f8fafc; --muted: #94a3b8; --border: rgba(139,92,246,0.25); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.navbar { padding: 18px 0; border-bottom: 1px solid var(--border); background: rgba(5, 5, 8, 0.94); position: sticky; top: 0; }
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.logo { font-family: 'Space Grotesk', sans-serif; font-size: 18px; font-weight: 700; color: #fff; }
.nav-links { display: flex; gap: 24px; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; }
.btn { padding: 10px 20px; border-radius: 6px; font-size: 13px; font-weight: 700; cursor: pointer; border: none; }
.btn-accent { background: var(--accent); color: #fff; }
.hero { text-align: center; padding: 90px 0 70px; background: radial-gradient(circle at 50% 20%, #1a1532 0%, var(--bg) 70%); }
.badge { display: inline-block; background: rgba(139,92,246,0.12); border: 1px solid var(--border); color: var(--accent); padding: 4px 12px; border-radius: 12px; font-size: 10px; font-weight: 700; margin-bottom: 20px; }
.hero-title { font-family: 'Space Grotesk', sans-serif; font-size: clamp(34px, 5vw, 60px); color: #fff; margin-bottom: 16px; }
.hero-desc { font-size: 17px; color: var(--muted); max-width: 640px; margin: 0 auto; }
.section { padding: 80px 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 32px; }
.card h3 { font-family: 'Space Grotesk', sans-serif; font-size: 20px; color: #fff; margin-bottom: 10px; }
.card p { font-size: 14px; color: var(--muted); }
.footer { border-top: 1px solid rgba(255,255,255,0.06); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('agency-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'agency-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(13,13,21,0.96);border:1px solid #8b5cf6;box-shadow:0 8px 32px rgba(139,92,246,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#8b5cf6">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 7: CAFE / RESTAURANT / ARTISANAL FOOD
# ============================================================================
def _build_cafe(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Playfair+Display:ital,wght@0,600;0,700;1,500&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar">
    <div class="nav-container">
      <a href="#" class="brand-logo">
        <span class="logo-icon">☕</span>
        <div class="logo-text">
          <span class="brand-title">{brand.upper()}</span>
          <span class="brand-sub">ARTISANAL ROASTERY</span>
        </div>
      </a>
      <ul class="nav-links">
        <li><a href="#home" class="active">Home</a></li>
        <li><a href="#menu">Menu</a></li>
        <li><a href="#about">Our Story</a></li>
        <li><a href="#hours">Hours & Location</a></li>
      </ul>
      <div class="nav-actions">
        <button class="cart-btn" id="cart-btn" onclick="showToast('Order Summary', 'Current order contains ' + cartCount + ' items.')">
          <span>🛍️</span>
          <span>Order</span>
          <span class="cart-count" id="cart-count">0</span>
        </button>
      </div>
    </div>
  </nav>

  <header class="hero" id="home">
    <div class="hero-content">
      <div class="badge-pill"><span class="badge-dot"></span><span>HANDCRAFTED SPECIALTY BEANS</span></div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-subtitle">{desc}</p>
      <div class="hero-cta-group">
        <a href="#menu" class="btn btn-primary">Explore Menu ☕</a>
        <a href="#about" class="btn btn-secondary">Our Roasting Story</a>
      </div>
    </div>
  </header>

  <section class="section" id="menu">
    <div class="container">
      <div class="section-header">
        <span class="section-tag">CURATED OFFERINGS</span>
        <h2 class="section-title">Artisanal Brews & Delicacies</h2>
        <p class="section-desc">Dialed in with laser precision every morning to accentuate the natural terroir of each origin.</p>
      </div>
      <div class="menu-grid">
        <article class="menu-card">
          <div class="card-icon">☕</div>
          <div class="card-head"><h3 class="item-title">Golden Amber Cortado</h3><span class="item-price">$5.25</span></div>
          <p class="item-desc">Double ristretto cut 1:1 with warm micro-foamed organic milk, dusted with raw vanilla sugar.</p>
          <button class="btn-order" onclick="addToCart('Golden Amber Cortado', 5.25)">Add to Order +</button>
        </article>
        <article class="menu-card">
          <div class="card-icon">🥐</div>
          <div class="card-head"><h3 class="item-title">French Almond Croissant</h3><span class="item-price">$4.75</span></div>
          <p class="item-desc">Hand-laminated Normandy butter pastry filled with rich almond frangipane cream.</p>
          <button class="btn-order" onclick="addToCart('French Almond Croissant', 4.75)">Add to Order +</button>
        </article>
      </div>
    </div>
  </section>

  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. All rights reserved.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""
    css = """/* Cafe Styling */
:root { --bg: #100c09; --card: #1c1511; --accent: #d97706; --text: #fef3c7; --muted: #a8a29e; --border: rgba(217,119,6,0.22); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.navbar { padding: 16px 20px; border-bottom: 1px solid var(--border); background: rgba(16,12,9,0.95); position: sticky; top: 0; }
.nav-container { display: flex; justify-content: space-between; align-items: center; max-width: 1100px; margin: 0 auto; }
.brand-logo { display: flex; align-items: center; gap: 10px; text-decoration: none; }
.brand-title { font-family: 'Playfair Display', serif; font-size: 18px; color: var(--text); font-weight: 700; }
.brand-sub { font-size: 9px; color: var(--accent); letter-spacing: 0.12em; display: block; }
.nav-links { display: flex; gap: 20px; list-style: none; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; }
.cart-btn { background: var(--accent); border: none; padding: 8px 16px; border-radius: 20px; color: #000; font-weight: 700; cursor: pointer; }
.hero { text-align: center; padding: 90px 20px 70px; background: radial-gradient(circle at 50% 20%, #261b14 0%, var(--bg) 75%); }
.badge-pill { display: inline-block; background: rgba(217,119,6,0.1); border: 1px solid var(--border); color: var(--accent); padding: 4px 12px; border-radius: 12px; font-size: 11px; margin-bottom: 16px; }
.hero-title { font-family: 'Playfair Display', serif; font-size: clamp(34px, 5vw, 60px); color: #fff; margin-bottom: 14px; }
.hero-subtitle { font-size: 17px; color: var(--muted); max-width: 600px; margin: 0 auto 30px; }
.hero-cta-group { display: flex; justify-content: center; gap: 14px; }
.btn { padding: 12px 24px; border-radius: 6px; font-weight: 700; text-decoration: none; cursor: pointer; border: none; font-size: 13px; }
.btn-primary { background: var(--accent); color: #000; }
.btn-secondary { background: transparent; border: 1px solid var(--border); color: var(--text); }
.section { padding: 80px 0; }
.section-header { text-align: center; margin-bottom: 40px; }
.section-title { font-family: 'Playfair Display', serif; font-size: 32px; color: #fff; margin: 8px 0; }
.menu-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 24px; }
.menu-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; }
.card-icon { font-size: 32px; margin-bottom: 12px; }
.card-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.item-title { font-family: 'Playfair Display', serif; font-size: 18px; color: #fff; }
.item-price { font-weight: 700; color: var(--accent); }
.item-desc { font-size: 13px; color: var(--muted); margin-bottom: 16px; }
.btn-order { width: 100%; background: transparent; border: 1px solid var(--border); color: var(--accent); padding: 8px; border-radius: 6px; font-weight: 700; cursor: pointer; }
.footer { border-top: 1px solid rgba(255,255,255,0.06); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('cafe-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'cafe-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(28,21,17,0.96);border:1px solid #d97706;box-shadow:0 8px 32px rgba(217,119,6,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#d97706">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}

let cartCount = 0;
function addToCart(item, price) {
  cartCount++;
  document.getElementById('cart-count').textContent = cartCount;
  showToast('ITEM ADDED', item + ' ($' + price.toFixed(2) + ') added to your order.');
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 8: PORTFOLIO & DEVELOPER RESUME
# ============================================================================
def _build_portfolio(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar"><div class="container nav-container"><a href="#" class="brand">{brand}<span class="dot">.</span></a><div class="nav-links"><a href="#projects">Work</a><a href="#about">About</a><a href="#contact" class="btn-sm">Contact</a></div></div></nav>
  <header class="hero"><div class="container"><div class="status-badge"><span class="pulse"></span>Available for Innovation</div><h1 class="hero-title">{title}</h1><p class="hero-desc">{desc}</p></div></header>
  <section class="section" id="projects"><div class="container grid"><div class="card"><h3>Autonomous Agent Architecture</h3><p>Real-time neural routing, local model execution, and sub-second tool synthesis.</p></div><div class="card"><h3>Distributed Vector Mesh</h3><p>Low-latency context retrieval across multimodal graph databases.</p></div></div></section>
  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. Built with Reo.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""
    css = """/* Portfolio Styling */
:root { --bg: #090d16; --bg-card: rgba(18, 24, 38, 0.7); --accent: #38bdf8; --text: #f1f5f9; --muted: #94a3b8; --border: rgba(56, 189, 248, 0.2); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Inter', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 24px; }
.navbar { position: sticky; top: 0; background: rgba(9, 13, 22, 0.9); backdrop-filter: blur(14px); border-bottom: 1px solid var(--border); padding: 16px 0; z-index: 100; }
.nav-container { display: flex; justify-content: space-between; align-items: center; }
.brand { font-family: 'Space Grotesk', sans-serif; font-size: 18px; font-weight: 700; color: #fff; text-decoration: none; }
.dot { color: var(--accent); }
.nav-links { display: flex; align-items: center; gap: 20px; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; }
.btn-sm { border: 1px solid var(--accent); padding: 6px 14px; border-radius: 8px; color: var(--accent) !important; }
.hero { padding: 90px 0 70px; text-align: left; }
.status-badge { display: inline-flex; align-items: center; gap: 8px; background: rgba(56,189,248,0.1); border: 1px solid var(--border); padding: 5px 12px; border-radius: 20px; font-size: 11px; color: var(--accent); font-weight: 600; margin-bottom: 20px; }
.pulse { width: 6px; height: 6px; border-radius: 50%; background: #10b981; }
.hero-title { font-family: 'Space Grotesk', sans-serif; font-size: clamp(34px, 5.5vw, 64px); font-weight: 700; line-height: 1.15; margin-bottom: 18px; color: #fff; }
.hero-desc { font-size: 18px; color: var(--muted); max-width: 680px; }
.section { padding: 80px 0; border-top: 1px solid var(--border); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 24px; }
.card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px; padding: 28px; }
.card h3 { font-family: 'Space Grotesk', sans-serif; font-size: 20px; color: #fff; margin-bottom: 8px; }
.card p { font-size: 14px; color: var(--muted); }
.footer { border-top: 1px solid var(--border); padding: 24px 0; font-size: 12px; color: var(--muted); }
"""
    js = """console.log('Portfolio initialized');"""
    return html, css, js


# ============================================================================
# ARCHETYPE 9: FITNESS & GYM
# ============================================================================
def _build_fitness(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@700&family=Plus+Jakarta+Sans:wght@500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar"><div class="container nav-box"><div class="logo">⚡ {brand.upper()} ATHLETICS</div><button class="btn btn-red" onclick="showToast('Trial Pass Claimed', 'Your day pass has been activated.')">Free Trial</button></div></nav>
  <header class="hero"><div class="container"><h1>{title}</h1><p>{desc}</p></div></header>
  <section class="section"><div class="container grid"><div class="card"><h3>Hyper-Strength & Conditioning</h3><p>Olympic barbells, custom power racks, and high-intensity coaching.</p></div><div class="card"><h3>Metabolic Recovery Lab</h3><p>Infrared saunas, cold plunge baths, and compression therapy.</p></div></div></section>
  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. All rights reserved.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""
    css = """/* Fitness Styling */
:root { --bg: #090a0d; --card: #13151b; --accent: #ef4444; --text: #f8fafc; --muted: #94a3b8; --border: rgba(239,68,68,0.25); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.navbar { padding: 16px 0; border-bottom: 1px solid var(--border); background: rgba(9, 10, 13, 0.95); position: sticky; top: 0; }
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.logo { font-family: 'Chakra Petch', sans-serif; font-size: 18px; color: #fff; font-weight: 700; }
.btn-red { background: var(--accent); color: #fff; border: none; padding: 8px 18px; border-radius: 6px; font-weight: 700; cursor: pointer; }
.hero { text-align: center; padding: 90px 0 70px; background: radial-gradient(circle at 50% 20%, #201013 0%, var(--bg) 75%); }
.hero h1 { font-family: 'Chakra Petch', sans-serif; font-size: clamp(34px, 5vw, 60px); color: #fff; margin-bottom: 14px; }
.hero p { font-size: 17px; color: var(--muted); max-width: 600px; margin: 0 auto; }
.section { padding: 80px 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 28px; }
.card h3 { font-family: 'Chakra Petch', sans-serif; font-size: 20px; color: #fff; margin-bottom: 8px; }
.card p { font-size: 14px; color: var(--muted); }
.footer { border-top: 1px solid rgba(255,255,255,0.06); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('fit-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'fit-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(19,21,27,0.96);border:1px solid #ef4444;box-shadow:0 8px 32px rgba(239,68,68,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#ef4444">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 10: GENERAL ECOMMERCE STORE
# ============================================================================
def _build_ecommerce(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    from .ecommerce_builder import build_ecommerce_site
    return build_ecommerce_site(name, title, desc, user_js)


# ============================================================================
# ARCHETYPE 11: SAAS & ENTERPRISE INTELLIGENCE
# ============================================================================
def _build_saas(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    brand = title.split(" - ")[0].replace("Welcome to ", "").strip()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav class="navbar">
    <div class="container nav-box">
      <div class="logo">⚡ {brand}</div>
      <div class="nav-links">
        <a href="#features">Features</a>
        <a href="#metrics">Performance</a>
        <a href="#pricing">Pricing</a>
      </div>
      <button class="btn btn-primary" onclick="showToast('Console Demo', 'Interactive sandbox environment active.')">Launch Console</button>
    </div>
  </nav>

  <header class="hero">
    <div class="container hero-box">
      <div class="pill">NEXT-GEN INTELLIGENCE SUITE</div>
      <h1 class="hero-title">{title}</h1>
      <p class="hero-desc">{desc}</p>
      <div class="cta-row">
        <button class="btn btn-primary" onclick="showToast('Trial Started', '30-day developer tier activated.')">Get Started Free →</button>
        <button class="btn btn-secondary" onclick="showToast('API Specifications', 'Opening developer API documentation.')">Explore API Docs</button>
      </div>
    </div>
  </header>

  <section class="section" id="features">
    <div class="container">
      <div class="sec-head"><h2>Built for Zero-Latency Execution</h2><p>Pioneering high-throughput intelligence designed for critical operations.</p></div>
      <div class="feature-grid">
        <div class="f-card"><h3>Instant Acceleration</h3><p>Proprietary neural pipeline delivering sub-50ms roundtrip execution.</p></div>
        <div class="f-card"><h3>Enterprise Security</h3><p>End-to-end encrypted protocol with zero data retention boundaries.</p></div>
        <div class="f-card"><h3>Autonomous Flow</h3><p>Self-healing workflow orchestration across distributed compute nodes.</p></div>
      </div>
    </div>
  </section>

  <footer class="footer"><div class="container"><p>&copy; 2026 {brand}. Built with Reo Autonomous Engine.</p></div></footer>
  <script src="script.js"></script>
</body>
</html>"""
    css = """/* SaaS Theme */
:root { --bg: #090d16; --card: rgba(18,24,38,0.7); --accent: #38bdf8; --text: #f8fafc; --muted: #94a3b8; --border: rgba(56,189,248,0.2); }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--bg); color: var(--text); font-family: 'Plus Jakarta Sans', sans-serif; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
.navbar { padding: 16px 0; border-bottom: 1px solid var(--border); background: rgba(9,13,22,0.9); position: sticky; top: 0; backdrop-filter: blur(14px); }
.nav-box { display: flex; justify-content: space-between; align-items: center; }
.logo { font-size: 18px; font-weight: 700; color: #fff; }
.nav-links { display: flex; gap: 20px; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 13px; }
.btn { padding: 10px 20px; border-radius: 8px; font-size: 13px; font-weight: 700; cursor: pointer; border: none; }
.btn-primary { background: var(--accent); color: #090d16; }
.btn-secondary { background: transparent; border: 1px solid var(--border); color: #fff; }
.hero { text-align: center; padding: 90px 0 70px; background: radial-gradient(circle at 50% 20%, #152336 0%, var(--bg) 75%); }
.pill { display: inline-block; background: rgba(56,189,248,0.1); border: 1px solid var(--border); color: var(--accent); padding: 4px 12px; border-radius: 12px; font-size: 10px; font-weight: 700; margin-bottom: 20px; }
.hero-title { font-size: clamp(32px, 5vw, 56px); font-weight: 700; color: #fff; margin-bottom: 16px; }
.hero-desc { font-size: 17px; color: var(--muted); max-width: 640px; margin: 0 auto 32px; }
.cta-row { display: flex; justify-content: center; gap: 12px; }
.section { padding: 70px 0; }
.sec-head { text-align: center; margin-bottom: 40px; }
.sec-head h2 { font-size: 28px; color: #fff; margin-bottom: 8px; }
.sec-head p { font-size: 14px; color: var(--muted); }
.feature-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
.f-card { background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 26px; }
.f-card h3 { font-size: 18px; color: #fff; margin-bottom: 8px; }
.f-card p { font-size: 13px; color: var(--muted); }
.footer { border-top: 1px solid var(--border); padding: 24px 0; text-align: center; font-size: 12px; color: var(--muted); }
"""
    js = """function showToast(title, msg) {
  let toast = document.getElementById('saas-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'saas-toast';
    toast.style.cssText = 'position:fixed;bottom:24px;right:24px;background:rgba(18,24,38,0.96);border:1px solid #38bdf8;box-shadow:0 8px 32px rgba(56,189,248,0.3);color:#fff;padding:14px 22px;border-radius:8px;font-family:sans-serif;font-size:13px;z-index:999999;backdrop-filter:blur(14px);transition:all 0.3s cubic-bezier(0.16,1,0.3,1);transform:translateY(20px);opacity:0;';
    document.body.appendChild(toast);
  }
  toast.innerHTML = `<div style="font-weight:700;letter-spacing:0.05em;color:#38bdf8">${title}</div><div style="font-size:12px;opacity:0.85;margin-top:3px;">${msg}</div>`;
  toast.style.opacity = '1';
  toast.style.transform = 'translateY(0)';
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(20px)';
  }, 3400);
}"""
    return html, css, js


# ============================================================================
# ARCHETYPE 12: UNIVERSAL CONTEXT-AWARE DYNAMIC SYNTHESIZER
# ============================================================================
def _build_universal(name: str, title: str, desc: str, user_js: str) -> tuple[str, str, str]:
    from .universal_builder import build_universal_site
    return build_universal_site(name, title, desc, user_js)
