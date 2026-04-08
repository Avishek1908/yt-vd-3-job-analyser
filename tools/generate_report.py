"""
Stage 4: Generate an AI-powered career advisory PDF from analysis data and email it via Resend.
Input: .tmp/analysis.json
Output: .tmp/report_{date}.pdf → emailed via Resend

Uses OpenAI to interpret raw job market data into actionable career insights,
then renders a premium dark-themed PDF report.
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timezone

import resend
from dotenv import load_dotenv
from fpdf import FPDF
import anthropic
from PIL import Image, ImageFilter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
INPUT_FILE = os.path.join(TMP_DIR, "analysis.json")
LOGO_FILE = os.path.join(PROJECT_ROOT, "My-logo.png")

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

# Color palette — Black + Cyan dark theme
COLORS = {
    "bg":          (10, 10, 10),        # Near-black page background
    "surface":     (18, 18, 18),        # Elevated surface (cards, rows)
    "surface_alt": (24, 24, 24),        # Alternate row
    "border":      (40, 40, 40),        # Subtle borders
    "accent":      (0, 229, 255),       # Electric cyan
    "accent_dim":  (0, 150, 167),       # Muted cyan for secondary elements
    "text":        (240, 240, 240),     # Primary text — near white
    "text_mid":    (160, 160, 160),     # Secondary text
    "text_muted":  (100, 100, 100),     # Tertiary text
    "white":       (255, 255, 255),     # Pure white for emphasis
    "header_text": (255, 255, 255),     # Table header text
    "language":    (0, 229, 255),       # Cyan
    "framework":   (0, 200, 130),       # Emerald
    "database":    (130, 100, 255),     # Soft purple
    "cloud":       (255, 170, 0),       # Amber
    "devops":      (255, 80, 120),      # Coral pink
    "tool":        (80, 200, 255),      # Sky blue
    "methodology": (255, 200, 60),      # Gold
    "soft_skill":  (180, 130, 255),     # Lavender
}

# Urgency badge colors
URGENCY_COLORS = {
    "High":     (0, 229, 255),      # Cyan
    "Medium":   (255, 200, 60),     # Gold
    "Optional": (100, 100, 100),    # Muted gray
}


# ---------------------------------------------------------------------------
# Watermark Preparation
# ---------------------------------------------------------------------------

def prepare_watermark(logo_path: str, opacity: float = 0.12) -> str:
    """
    Create a blurred, semi-transparent watermark PNG from the logo.
    Sized to full A4 page (595x842px at 72dpi), logo centered at ~55% page width.
    Returns path to a temp PNG file.
    """
    img = Image.open(logo_path).convert("RGBA")

    # Scale logo to ~55% of page width
    page_w, page_h = 595, 842
    target_w = int(page_w * 0.55)
    target_h = int(img.height * (target_w / img.width))
    img = img.resize((target_w, target_h), Image.LANCZOS)

    # Blur
    img = img.filter(ImageFilter.GaussianBlur(radius=10))

    # Reduce opacity via alpha channel
    r, g, b, a = img.split()
    a = a.point(lambda x: int(x * opacity))
    img = Image.merge("RGBA", (r, g, b, a))

    # Center on transparent A4 canvas
    canvas = Image.new("RGBA", (page_w, page_h), (0, 0, 0, 0))
    x = (page_w - target_w) // 2
    y = (page_h - target_h) // 2
    canvas.paste(img, (x, y), img)

    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False, dir=TMP_DIR)
    canvas.save(tmp.name, "PNG")
    return tmp.name


# ---------------------------------------------------------------------------
# AI Insights Generation
# ---------------------------------------------------------------------------

def generate_insights(data: dict) -> dict:
    """Call OpenAI to interpret raw job data into actionable career insights."""
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    # Build a concise data summary for the prompt
    top_skills = data.get("ranked_skills", [])[:20]
    categories = data.get("by_category", {})
    roadmap = data.get("learning_roadmap", {})

    skills_summary = "\n".join(
        f"- {s['name']} ({s['category_label']}): {s['pct_of_jobs']}% of jobs, count={s['count']}, trend={s.get('trend','new')}"
        for s in top_skills
    )

    category_summary = "\n".join(
        f"- {v['label']}: {', '.join(s['name'] for s in v['skills'][:8])}"
        for v in categories.values()
    )

    prompt = f"""You are a senior tech career advisor writing a practical career guide — NOT a data report.

CRITICAL RULES:
- Every section must answer: "What should I do next?"
- Write like a direct, experienced mentor. Short sentences. No jargon.
- Replace "learn X" with "build X that demonstrates Y" everywhere
- No data dumps. Every stat must be interpreted and connected to an action.
- NOT: "Python appears in 22% of jobs" — BUT: "Python is the entry ticket. Without it, most listings won't even consider you."

DATA SNAPSHOT ({data.get('date', 'today')}):
- {data.get('total_jobs_analyzed', 0)} jobs analyzed from {', '.join(data.get('sources', {}).keys())}
- {data.get('total_unique_skills', 0)} unique skills identified

TOP 20 SKILLS:
{skills_summary}

CATEGORIES:
{category_summary}

Return a JSON object with EXACTLY these keys:

{{
  "executive_summary": "3-4 sentences. What matters most this week and the single most important thing to do. Start with the biggest takeaway. Be specific.",

  "what_this_means": [
    "Reassurance + first specific observation about what to prioritize (2-3 sentences)",
    "Where to focus first and why — reference an actual skill from the data (2-3 sentences)",
    "One surprising or counterintuitive thing from the data (2-3 sentences)"
  ],

  "top_skills_insights": [
    {{
      "name": "Skill name",
      "why_it_matters": "1-2 sentences interpreting WHY this skill matters right now. Not the stat — the implication.",
      "what_companies_test": "What interviewers actually ask or test in real interviews for this skill. Be specific: algorithms, system design questions, live coding tasks, etc.",
      "portfolio_project": "One concrete, portfolio-ready project that proves this skill. Format: 'Build [X] that [demonstrates Y capability]'. Be specific.",
      "common_mistake": "The single most common mistake candidates make with this skill. One sentence, direct.",
      "roles_unlocked": "Specific role titles this opens (e.g. 'Backend Engineer, Platform Engineer, SRE')",
      "level": "entry / mid / high-paying",
      "urgency": "High / Medium / Optional",
      "action": "One concrete next step. Start with a verb. 'Build', 'Deploy', 'Add to your GitHub', etc."
    }}
  ],

  "skill_progression": [
    {{
      "base_skill": "The foundational skill (e.g. Python)",
      "chain": [
        {{"combo": ["Python"], "label": "basic qualification", "outcome": "passes ATS resume screening, gets recruiter calls"}},
        {{"combo": ["Python", "Machine Learning"], "label": "competitive", "outcome": "qualifies for data science and ML engineer roles"}},
        {{"combo": ["Python", "Machine Learning", "APIs", "Docker"], "label": "job-ready", "outcome": "full ML engineer, $90k-$130k range"}}
      ]
    }},
    {{
      "base_skill": "Second most important base skill from the data",
      "chain": [
        {{"combo": ["Skill"], "label": "basic qualification", "outcome": "specific outcome"}},
        {{"combo": ["Skill", "Addition"], "label": "competitive", "outcome": "specific outcome"}},
        {{"combo": ["Skill", "Addition", "More"], "label": "job-ready", "outcome": "specific outcome with salary range"}}
      ]
    }}
  ],

  "if_then_guidance": [
    "If you focus on X this month, you qualify for Y% of roles in [specific category]...",
    "If you already know A, adding B makes you competitive for [specific role type] because...",
    "If you combine X + Y + Z, you unlock [specific high-paying niche] where demand exceeds supply..."
  ],

  "patterns": [
    "A pattern about skill COMBINATIONS employers actually hire for — not individual skills",
    "What separates candidates who get offers from those who get rejected at the same skill level",
    "A surprising pattern or counterintuitive finding from this specific data"
  ],

  "learning_strategy": {{
    "starting_from_scratch": [
      "Step 1: Build [specific project] using [skill] — this proves [specific capability] to employers",
      "Step 2: Extend it by adding [skill] to handle [real-world problem] — this unlocks [role type]",
      "Step 3: Deploy [project] with [skill] and document it on GitHub — this is what hiring managers check"
    ],
    "already_know_basics": [
      "Step 1: Build [portfolio-ready project] that shows you can [specific senior-level task]",
      "Step 2: Add [complementary skill] to your stack — it multiplies your value for [specific roles]",
      "Step 3: Contribute to or build [open-source/deployable thing] to show production-level experience"
    ]
  }},

  "what_to_ignore": [
    {{
      "skill": "Specific skill name",
      "reason": "Why to ignore it now — oversaturated, low ROI, or hype exceeds actual demand. Be direct."
    }},
    {{
      "skill": "Another skill",
      "reason": "Specific reason with market context."
    }},
    {{
      "skill": "Third skill",
      "reason": "Specific reason."
    }}
  ],

  "tradeoffs": [
    "An honest take on where hype exceeds reality — name the skill and explain why it's not worth chasing right now",
    "Which popular skill has the most oversaturated junior candidate pool, and what to do instead",
    "One thing most career advice gets wrong about this week's data"
  ],

  "action_plan": {{
    "days_1_3": {{
      "title": "Days 1-3: Quick wins",
      "tasks": ["Build [specific thing] to prove [specific skill]", "Set up [specific tool/environment] so you can [outcome]", "Add [specific item] to your GitHub/portfolio"]
    }},
    "days_4_7": {{
      "title": "Days 4-7: Build momentum",
      "tasks": ["Extend your Day 1-3 project with [specific feature]", "Build [specific small project] that demonstrates [skill combo]", "Deploy [something] so it has a live URL"]
    }},
    "days_8_14": {{
      "title": "Days 8-14: Go deeper",
      "tasks": ["Build [more complex project] that would appear in a technical interview", "Add [skill] integration to prove you can work across the stack", "Document your project with a clear README showing the problem it solves"]
    }},
    "days_15_30": {{
      "title": "Days 15-30: Ship something real",
      "tasks": ["Ship a complete project combining [top 3 skills from data] with a live demo", "Apply to [specific role type] using your new portfolio as evidence", "Prepare answers for the top 3 interview questions for your target role"]
    }}
  }},

  "role_paths": [
    {{
      "role": "Role title (e.g. Backend Engineer)",
      "level": "entry / mid / high-paying",
      "key_skills": ["Skill1", "Skill2", "Skill3"],
      "market_fit": "Specific assessment referencing actual data: how many listings, what's missing from most candidates, what tips the odds"
    }},
    {{
      "role": "Second role",
      "level": "entry / mid / high-paying",
      "key_skills": ["Skill1", "Skill2", "Skill3"],
      "market_fit": "Specific assessment"
    }},
    {{
      "role": "Third role",
      "level": "entry / mid / high-paying",
      "key_skills": ["Skill1", "Skill2", "Skill3"],
      "market_fit": "Specific assessment"
    }}
  ]
}}

For top_skills_insights, include the top 8 skills only. Return ONLY valid JSON, no markdown."""

    print("[AI] Generating career insights...")
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
    )

    # Extract JSON from response
    raw_text = response.content[0].text
    # Handle case where Claude wraps JSON in markdown code blocks
    if "```json" in raw_text:
        raw_text = raw_text.split("```json")[1].split("```")[0].strip()
    elif "```" in raw_text:
        raw_text = raw_text.split("```")[1].split("```")[0].strip()
    insights = json.loads(raw_text)
    print("[AI] Insights generated successfully")

    # Cache insights for debugging
    cache_path = os.path.join(TMP_DIR, "insights.json")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2)

    return insights


# ---------------------------------------------------------------------------
# PDF Report Class
# ---------------------------------------------------------------------------

class ReportPDF(FPDF):
    def __init__(self, report_date: str):
        super().__init__()
        self.report_date = report_date
        font_dir = "C:/Windows/Fonts"
        self.add_font("Arial", "", os.path.join(font_dir, "arial.ttf"))
        self.add_font("Arial", "B", os.path.join(font_dir, "arialbd.ttf"))
        self.add_font("Arial", "I", os.path.join(font_dir, "ariali.ttf"))
        self.add_font("Arial", "BI", os.path.join(font_dir, "arialbi.ttf"))
        self._watermark_path = prepare_watermark(LOGO_FILE) if os.path.exists(LOGO_FILE) else None

    def _fill_page_bg(self):
        self.set_fill_color(*COLORS["bg"])
        self.rect(0, 0, 210, 297, "F")

    def header(self):
        self._fill_page_bg()

        # Full-page watermark — drawn first so content renders on top
        if self._watermark_path:
            self.image(self._watermark_path, x=0, y=0, w=210, h=297)

        # Header surface bar
        self.set_fill_color(*COLORS["surface"])
        self.rect(0, 0, 210, 32, "F")

        # Title
        self.set_xy(12, 5)
        self.set_font("Arial", "B", 22)
        self.set_text_color(*COLORS["white"])
        self.cell(100, 10, "Mind-Gather")

        # Subtitle
        self.set_xy(12, 17)
        self.set_font("Arial", "", 9)
        self.set_text_color(*COLORS["text_muted"])
        self.cell(80, 6, "Job Market Intelligence Report")

        # Date — right-aligned
        self.set_xy(140, 13)
        self.set_font("Arial", "B", 9)
        self.set_text_color(*COLORS["accent"])
        self.cell(58, 6, self.report_date, align="R")

        # Cyan accent line
        self.set_fill_color(*COLORS["accent"])
        self.rect(0, 32, 210, 0.6, "F")

        self.set_y(37)

    def footer(self):
        self.set_fill_color(*COLORS["border"])
        self.rect(0, 283, 210, 0.3, "F")
        self.set_fill_color(*COLORS["surface"])
        self.rect(0, 283.3, 210, 13.7, "F")
        self.set_y(-12)
        self.set_font("Arial", "", 7)
        self.set_text_color(*COLORS["text_muted"])
        self.cell(95, 10, "Sources: Google Jobs, We Work Remotely, RemoteOK")
        self.set_text_color(*COLORS["accent_dim"])
        self.cell(95, 10, f"Page {self.page_no()}", align="R")

    # --- Layout primitives ---

    def _check_page_break(self, needed_height: float = 30):
        if self.get_y() + needed_height > 270:
            self.add_page()

    def section_title(self, title: str):
        self._check_page_break(20)
        self.ln(6)
        y = self.get_y()
        self.set_fill_color(*COLORS["accent"])
        self.rect(10, y + 1, 2.5, 9, "F")
        self.set_xy(16, y)
        self.set_font("Arial", "B", 14)
        self.set_text_color(*COLORS["white"])
        self.cell(0, 10, title.upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_fill_color(*COLORS["border"])
        self.rect(16, self.get_y(), 100, 0.3, "F")
        self.ln(4)

    def _body_text(self, text: str, bold: bool = False):
        """Render a paragraph of body text with proper wrapping."""
        style = "B" if bold else ""
        self.set_font("Arial", style, 10)
        self.set_text_color(*COLORS["text"])
        self.set_x(14)
        self.multi_cell(182, 5.5, text)
        self.ln(2)

    def _accent_text(self, text: str):
        """Render text in accent cyan."""
        self.set_font("Arial", "I", 10)
        self.set_text_color(*COLORS["accent"])
        self.set_x(14)
        self.multi_cell(182, 5.5, text)
        self.ln(2)

    def _bullet_point(self, text: str, indent: float = 18):
        """Render a bullet point."""
        self._check_page_break(12)
        self.set_x(indent)
        self.set_font("Arial", "", 9)
        self.set_text_color(*COLORS["accent_dim"])
        self.cell(5, 5.5, ">")
        self.set_text_color(*COLORS["text"])
        self.multi_cell(182 - (indent - 10) - 5, 5.5, text)
        self.ln(1)

    def _card_block(self, text: str):
        """Render text inside a dark surface card."""
        self._check_page_break(20)
        y = self.get_y()
        # We'll measure height first via a dry run
        self.set_font("Arial", "", 10)
        # Estimate lines needed
        lines = max(1, len(text) // 80 + 1)
        card_h = lines * 5.5 + 8

        self.set_fill_color(*COLORS["surface"])
        self.rect(12, y, 186, card_h, "F")
        # Left accent bar
        self.set_fill_color(*COLORS["accent"])
        self.rect(12, y, 1.5, card_h, "F")

        self.set_xy(18, y + 4)
        self.set_text_color(*COLORS["text"])
        self.multi_cell(174, 5.5, text)
        self.set_y(y + card_h + 3)

    # --- Content sections ---

    def summary_box(self, data: dict):
        """Render premium stats cards."""
        y = self.get_y()
        stats = [
            ("JOBS ANALYZED", str(data["total_jobs_analyzed"])),
            ("SKILLS IDENTIFIED", str(data["total_unique_skills"])),
            ("SOURCES", str(len(data.get("sources", {})))),
        ]

        card_width = 56
        gap = 6
        start_x = 12

        for i, (label, value) in enumerate(stats):
            x = start_x + i * (card_width + gap)
            self.set_fill_color(*COLORS["surface"])
            self.rect(x, y, card_width, 24, "F")
            self.set_fill_color(*COLORS["accent"])
            self.rect(x, y, card_width, 1.2, "F")

            self.set_xy(x + 4, y + 4)
            self.set_font("Arial", "B", 20)
            self.set_text_color(*COLORS["accent"])
            self.cell(card_width - 8, 9, value)

            self.set_xy(x + 4, y + 14)
            self.set_font("Arial", "", 7)
            self.set_text_color(*COLORS["text_muted"])
            self.cell(card_width - 8, 5, label)

        self.set_y(y + 30)

        sources = data.get("sources", {})
        if sources:
            source_str = "  \u00b7  ".join(f"{k}: {v}" for k, v in sources.items())
            self.set_font("Arial", "I", 8)
            self.set_text_color(*COLORS["text_muted"])
            self.cell(0, 5, source_str, new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

    def executive_summary(self, text: str):
        """Render the AI-generated executive summary."""
        self.section_title("Executive Summary")
        self._accent_text("Here's what you need to know in 30 seconds:")
        self._card_block(text)

    def what_this_means(self, insights: list[str]):
        """Render 'What This Means For You' section."""
        self.section_title("What This Means For You")
        for insight in insights:
            self._bullet_point(insight)
        self.ln(2)

    def skills_table(self, skills: list[dict], max_rows: int = 15):
        """Render dark-themed skills table."""
        col_widths = [14, 54, 38, 22, 28, 19]
        headers = ["#", "SKILL", "CATEGORY", "COUNT", "% JOBS", "TREND"]

        self.set_fill_color(*COLORS["surface"])
        self.set_text_color(*COLORS["accent"])
        self.set_font("Arial", "B", 8)
        self.set_draw_color(*COLORS["border"])

        for w, h in zip(col_widths, headers):
            self.cell(w, 9, h, border=0, fill=True, align="C")
        self.ln()

        self.set_fill_color(*COLORS["accent"])
        self.rect(10, self.get_y(), 175, 0.4, "F")

        self.set_font("Arial", "", 9)
        for i, skill in enumerate(skills[:max_rows]):
            if i % 2 == 0:
                self.set_fill_color(*COLORS["surface"])
            else:
                self.set_fill_color(*COLORS["surface_alt"])

            self.set_text_color(*COLORS["text_muted"])
            self.cell(col_widths[0], 7, str(skill["rank"]), fill=True, align="C")

            self.set_text_color(*COLORS["white"])
            self.cell(col_widths[1], 7, skill["name"], fill=True)

            cat_color = COLORS.get(skill["category"], COLORS["accent_dim"])
            self.set_text_color(*cat_color)
            self.set_font("Arial", "B", 8)
            self.cell(col_widths[2], 7, skill.get("category_label", skill["category"]), fill=True, align="C")
            self.set_font("Arial", "", 9)

            self.set_text_color(*COLORS["text_mid"])
            self.cell(col_widths[3], 7, str(skill["count"]), fill=True, align="C")

            self.set_text_color(*COLORS["text"])
            self.cell(col_widths[4], 7, f"{skill['pct_of_jobs']}%", fill=True, align="C")

            trend = skill.get("trend", "new")
            if trend.startswith("+"):
                self.set_text_color(0, 220, 130)
            elif trend.startswith("-"):
                self.set_text_color(255, 70, 70)
            else:
                self.set_text_color(*COLORS["text_muted"])
            self.cell(col_widths[5], 7, trend, fill=True, align="C")
            self.ln()

            if i < min(len(skills), max_rows) - 1:
                self.set_fill_color(*COLORS["border"])
                self.rect(10, self.get_y(), 175, 0.15, "F")

    def _label_row(self, label: str, text: str, label_color: tuple, indent: float = 16):
        """Render a labeled row: [LABEL] text, wrapping text only."""
        self._check_page_break(10)
        x = indent
        self.set_xy(x, self.get_y())
        self.set_font("Arial", "B", 7.5)
        self.set_text_color(*label_color)
        label_w = self.get_string_width(label) + 2
        self.cell(label_w, 5, label)
        self.set_font("Arial", "", 8)
        self.set_text_color(*COLORS["text"])
        self.multi_cell(186 - x - label_w, 5, text)

    def top_skills_with_context(self, skill_insights: list[dict]):
        """Render career-guide skill cards with test expectations, portfolio project, and mistakes."""
        self.section_title("Top Skills - Career Guide")
        self._accent_text("What to build, what interviewers test, and the mistake that kills most candidates.")
        self.ln(2)

        for skill in skill_insights:
            self._check_page_break(65)
            y = self.get_y()
            name = skill.get("name", "Unknown")
            urgency = skill.get("urgency", "Medium")
            level = skill.get("level", "")
            why = skill.get("why_it_matters", "")
            what_tested = skill.get("what_companies_test", "")
            project = skill.get("portfolio_project", "")
            mistake = skill.get("common_mistake", "")
            roles = skill.get("roles_unlocked", "")
            action = skill.get("action", "")

            # --- Skill name header row ---
            self.set_fill_color(*COLORS["surface"])
            self.rect(12, y, 186, 9, "F")
            self.set_fill_color(*COLORS["accent"])
            self.rect(12, y, 2, 9, "F")

            self.set_xy(17, y + 1.5)
            self.set_font("Arial", "B", 11)
            self.set_text_color(*COLORS["white"])
            self.cell(100, 6, name)

            # Level badge
            if level:
                level_colors = {
                    "entry": (0, 180, 100),
                    "mid": (255, 200, 60),
                    "high-paying": (255, 100, 60),
                }
                lc = level_colors.get(level.lower().replace(" ", "-"), COLORS["accent_dim"])
                self.set_xy(140, y + 2)
                self.set_fill_color(*lc)
                self.set_font("Arial", "B", 7)
                self.set_text_color(*COLORS["bg"])
                lw = self.get_string_width(level.upper()) + 6
                self.cell(lw, 5, level.upper(), fill=True, align="C")

            # Urgency badge
            badge_color = URGENCY_COLORS.get(urgency, COLORS["text_muted"])
            self.set_xy(165, y + 2)
            self.set_fill_color(*badge_color)
            self.set_font("Arial", "B", 7)
            self.set_text_color(*COLORS["bg"])
            bw = self.get_string_width(urgency) + 6
            self.cell(bw, 5, urgency, fill=True, align="C")

            self.set_y(y + 10)

            # Why it matters
            if why:
                self.set_x(16)
                self.set_font("Arial", "I", 8.5)
                self.set_text_color(*COLORS["text_mid"])
                self.multi_cell(182, 4.5, why)
                self.ln(1)

            # What companies test
            if what_tested:
                self._check_page_break(14)
                self.set_fill_color(*COLORS["surface"])
                self.rect(16, self.get_y(), 182, 6, "F")
                self.set_xy(18, self.get_y() + 0.5)
                self.set_font("Arial", "B", 7.5)
                self.set_text_color(255, 170, 0)   # Amber
                self.cell(38, 5, "WHAT THEY TEST:")
                self.set_font("Arial", "", 8)
                self.set_text_color(*COLORS["text"])
                self.multi_cell(182 - 38 - 4, 5, what_tested)

            # Portfolio project
            if project:
                self._check_page_break(14)
                self.set_fill_color(10, 40, 40)    # Dark teal tint
                self.rect(16, self.get_y(), 182, 6, "F")
                self.set_xy(18, self.get_y() + 0.5)
                self.set_font("Arial", "B", 7.5)
                self.set_text_color(*COLORS["accent"])
                self.cell(34, 5, "BUILD THIS:")
                self.set_font("Arial", "", 8)
                self.set_text_color(*COLORS["text"])
                self.multi_cell(182 - 34 - 4, 5, project)

            # Common mistake
            if mistake:
                self._check_page_break(14)
                self.set_fill_color(40, 15, 15)    # Dark red tint
                self.rect(16, self.get_y(), 182, 6, "F")
                self.set_xy(18, self.get_y() + 0.5)
                self.set_font("Arial", "B", 7.5)
                self.set_text_color(255, 80, 80)   # Red
                self.cell(38, 5, "COMMON MISTAKE:")
                self.set_font("Arial", "", 8)
                self.set_text_color(*COLORS["text"])
                self.multi_cell(182 - 38 - 4, 5, mistake)

            # Roles + action footer
            self.ln(1)
            self._label_row("UNLOCKS:", roles, COLORS["accent_dim"])
            self._label_row("DO THIS:", action, COLORS["accent"])
            self.ln(5)

    def if_then_guidance(self, guidance: list[str]):
        """Render if/then action guidance."""
        self.section_title("If You Do This -> Then This")
        for item in guidance:
            self._check_page_break(15)
            y = self.get_y()
            # Mini card per item
            self.set_fill_color(*COLORS["surface"])
            lines = max(1, len(item) // 85 + 1)
            h = lines * 5.5 + 6
            self.rect(12, y, 186, h, "F")
            # Arrow indicator
            self.set_fill_color(*COLORS["accent"])
            self.rect(12, y, 1.5, h, "F")
            self.set_xy(18, y + 3)
            self.set_font("Arial", "", 9.5)
            self.set_text_color(*COLORS["text"])
            self.multi_cell(174, 5.5, item)
            self.set_y(y + h + 3)

    def patterns_section(self, patterns: list[str]):
        """Render market patterns."""
        self.section_title("Patterns & Combinations")
        self._accent_text("The market doesn't hire single skills. It hires combinations.")
        self.ln(1)
        for pattern in patterns:
            self._bullet_point(pattern)
        self.ln(2)

    def learning_strategy(self, strategy: dict):
        """Render learning strategy for different levels."""
        self.section_title("Your Learning Strategy")

        # Starting from scratch
        self._check_page_break(30)
        y = self.get_y()
        self.set_fill_color(*COLORS["surface"])
        self.rect(12, y, 186, 8, "F")
        self.set_fill_color(*COLORS["accent"])
        self.rect(12, y, 186, 1, "F")
        self.set_xy(16, y + 1)
        self.set_font("Arial", "B", 10)
        self.set_text_color(*COLORS["white"])
        self.cell(0, 7, "IF YOU'RE STARTING FROM SCRATCH...")
        self.set_y(y + 10)

        for step in strategy.get("starting_from_scratch", []):
            self._bullet_point(step, indent=20)

        self.ln(3)

        # Already know basics
        self._check_page_break(30)
        y = self.get_y()
        self.set_fill_color(*COLORS["surface"])
        self.rect(12, y, 186, 8, "F")
        self.set_fill_color(*COLORS["accent_dim"])
        self.rect(12, y, 186, 1, "F")
        self.set_xy(16, y + 1)
        self.set_font("Arial", "B", 10)
        self.set_text_color(*COLORS["white"])
        self.cell(0, 7, "IF YOU ALREADY KNOW THE BASICS...")
        self.set_y(y + 10)

        for step in strategy.get("already_know_basics", []):
            self._bullet_point(step, indent=20)

        self.ln(2)

    def tradeoffs_section(self, tradeoffs: list[str]):
        """Render honest tradeoffs and real talk."""
        self.section_title("Real Talk")
        self._accent_text("Honest takes so you don't waste your time.")
        self.ln(1)
        for item in tradeoffs:
            self._check_page_break(15)
            y = self.get_y()
            self.set_fill_color(*COLORS["surface"])
            lines = max(1, len(item) // 85 + 1)
            h = lines * 5.5 + 6
            self.rect(12, y, 186, h, "F")
            # Warning-style left bar
            self.set_fill_color(255, 200, 60)  # Gold warning
            self.rect(12, y, 1.5, h, "F")
            self.set_xy(18, y + 3)
            self.set_font("Arial", "", 9.5)
            self.set_text_color(*COLORS["text"])
            self.multi_cell(174, 5.5, item)
            self.set_y(y + h + 3)

    def action_plan(self, plan: dict):
        """Render 30-day action plan in 4 phases."""
        self.section_title("Your 30-Day Action Plan")

        phase_keys = ["days_1_3", "days_4_7", "days_8_14", "days_15_30"]
        badge_labels = {
            "days_1_3": "DAYS 1-3",
            "days_4_7": "DAYS 4-7",
            "days_8_14": "WEEK 2",
            "days_15_30": "MONTH",
        }
        # First two phases get bright accent, last two get dim
        bright_phases = {"days_1_3", "days_4_7"}

        for phase_key in phase_keys:
            phase = plan.get(phase_key, {})
            if not phase:
                continue

            self._check_page_break(35)
            y = self.get_y()
            title = phase.get("title", "")
            tasks = phase.get("tasks", [])

            # Phase header card
            self.set_fill_color(*COLORS["surface"])
            self.rect(12, y, 186, 8, "F")

            # Badge
            is_bright = phase_key in bright_phases
            self.set_fill_color(*COLORS["accent"] if is_bright else COLORS["accent_dim"])
            badge_text = badge_labels.get(phase_key, phase_key.upper())
            badge_w = max(20, len(badge_text) * 2.5 + 6)
            self.rect(14, y + 1.5, badge_w, 5, "F")
            self.set_xy(14, y + 1.5)
            self.set_font("Arial", "B", 7)
            self.set_text_color(*COLORS["bg"])
            self.cell(badge_w, 5, badge_text, align="C")

            self.set_xy(14 + badge_w + 4, y)
            self.set_font("Arial", "B", 10)
            self.set_text_color(*COLORS["white"])
            self.cell(0, 8, title)
            self.set_y(y + 10)

            for task in tasks:
                self._bullet_point(task, indent=20)

            self.ln(3)

    def role_paths(self, paths: list[dict]):
        """Render role-based career paths with level indicators."""
        self.section_title("Role-Based Paths")
        self._accent_text("Choose your path. Each requires different skill combinations.")
        self.ln(2)

        level_colors = {
            "entry":       (0, 180, 100),
            "mid":         (255, 200, 60),
            "high-paying": (255, 100, 60),
        }

        for path in paths:
            self._check_page_break(32)
            y = self.get_y()
            role = path.get("role", "")
            level = path.get("level", "")
            skills = path.get("key_skills", [])
            fit = path.get("market_fit", "")

            self.set_fill_color(*COLORS["surface"])
            self.rect(12, y, 186, 26, "F")

            # Role name
            self.set_xy(16, y + 2)
            self.set_font("Arial", "B", 11)
            self.set_text_color(*COLORS["accent"])
            self.cell(120, 6, role)

            # Level badge
            if level:
                lc = level_colors.get(level.lower().replace(" ", "-"), COLORS["accent_dim"])
                self.set_xy(155, y + 3)
                self.set_fill_color(*lc)
                self.set_font("Arial", "B", 7)
                self.set_text_color(*COLORS["bg"])
                lw = self.get_string_width(level.upper()) + 6
                self.cell(lw, 5, level.upper(), fill=True, align="C")

            # Skills pills
            self.set_xy(16, y + 10)
            self.set_font("Arial", "B", 8)
            for skill_name in skills:
                self.set_fill_color(*COLORS["surface_alt"])
                self.set_text_color(*COLORS["white"])
                sw = self.get_string_width(skill_name) + 6
                self.cell(sw, 5, skill_name, fill=True, align="C")
                self.cell(2, 5, "")

            # Market fit
            self.set_xy(16, y + 18)
            self.set_font("Arial", "", 8)
            self.set_text_color(*COLORS["text_mid"])
            self.multi_cell(178, 4.5, fit)

            self.set_y(max(self.get_y(), y + 28) + 2)

    def skill_progression_section(self, progressions: list[dict]):
        """Render skill combination progression chains."""
        self.section_title("Skill Progression Paths")
        self._accent_text("One skill gets you a callback. The right combination gets you the offer.")
        self.ln(2)

        LEVEL_COLORS = {
            "basic qualification": (100, 100, 100),
            "competitive":         (255, 200, 60),
            "job-ready":           (0, 229, 255),
        }

        for prog in progressions:
            base = prog.get("base_skill", "")
            chain = prog.get("chain", [])
            if not chain:
                continue

            self._check_page_break(len(chain) * 18 + 10)

            # Base skill header
            self.set_font("Arial", "B", 10)
            self.set_text_color(*COLORS["white"])
            self.set_x(14)
            self.cell(0, 7, f"Starting with: {base}", new_x="LMARGIN", new_y="NEXT")

            for step in chain:
                combo = step.get("combo", [])
                label = step.get("label", "").lower()
                outcome = step.get("outcome", "")

                lc = LEVEL_COLORS.get(label, COLORS["accent_dim"])
                self._check_page_break(16)
                y = self.get_y()

                # Row background
                self.set_fill_color(*COLORS["surface"])
                self.rect(16, y, 182, 13, "F")

                # Level dot
                self.set_fill_color(*lc)
                self.rect(16, y, 3, 13, "F")

                # Skills combo pills
                self.set_xy(22, y + 2)
                self.set_font("Arial", "B", 8)
                for skill_name in combo:
                    self.set_fill_color(*COLORS["surface_alt"])
                    self.set_text_color(*COLORS["white"])
                    sw = self.get_string_width(skill_name) + 5
                    self.cell(sw, 5, skill_name, fill=True, align="C")
                    self.cell(2, 5, "")

                # Arrow + label
                self.set_font("Arial", "B", 7.5)
                self.set_text_color(*lc)
                label_x = self.get_x() + 3
                self.set_xy(label_x, y + 2)
                self.cell(30, 5, f"= {label.upper()}")

                # Outcome
                self.set_xy(22, y + 8)
                self.set_font("Arial", "I", 7.5)
                self.set_text_color(*COLORS["text_mid"])
                self.cell(176, 4.5, outcome)

                self.set_y(y + 15)

            self.ln(3)

    def what_to_ignore_section(self, items: list[dict]):
        """Render 'What to ignore for now' section."""
        self.section_title("What to Ignore For Now")
        self._accent_text("Don't waste time chasing these. Low ROI, oversaturated, or hype without demand.")
        self.ln(2)

        for item in items:
            skill = item.get("skill", "")
            reason = item.get("reason", "")
            if not skill:
                continue

            self._check_page_break(16)
            y = self.get_y()

            self.set_fill_color(*COLORS["surface"])
            lines = max(1, len(reason) // 90 + 1)
            h = lines * 5 + 10
            self.rect(14, y, 182, h, "F")

            # Red-ish left bar
            self.set_fill_color(120, 40, 40)
            self.rect(14, y, 2, h, "F")

            # Skill name + X mark
            self.set_xy(19, y + 2)
            self.set_font("Arial", "B", 9)
            self.set_text_color(255, 100, 80)
            self.cell(0, 5, f"Skip: {skill}", new_x="LMARGIN", new_y="NEXT")

            self.set_x(19)
            self.set_font("Arial", "", 8)
            self.set_text_color(*COLORS["text_mid"])
            self.multi_cell(174, 4.5, reason)
            self.set_y(y + h + 3)

    def category_breakdown(self, by_category: dict):
        """Render category cards on dark background."""
        for cat_key, cat_data in by_category.items():
            cat_color = COLORS.get(cat_key, COLORS["accent_dim"])
            self._check_page_break(18)
            y = self.get_y()

            self.set_fill_color(*COLORS["surface"])
            self.rect(10, y, 190, 7, "F")
            self.set_fill_color(*cat_color)
            self.rect(13, y + 2.5, 3, 3, "F")

            self.set_xy(19, y)
            self.set_font("Arial", "B", 10)
            self.set_text_color(*cat_color)
            self.cell(0, 7, cat_data["label"])
            self.ln()

            self.set_font("Arial", "", 9)
            self.set_text_color(*COLORS["text_mid"])
            skills = cat_data["skills"][:10]
            skill_strs = [f"{s['name']} ({s['count']})" for s in skills]
            text = "  \u00b7  ".join(skill_strs)
            self.set_x(19)
            self.multi_cell(181, 5, text)
            self.ln(3)


# ---------------------------------------------------------------------------
# PDF Generation
# ---------------------------------------------------------------------------

def generate_pdf(data: dict) -> str:
    """Generate the AI-powered advisory PDF report."""
    report_date = data.get("date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    output_path = os.path.join(TMP_DIR, f"report_{report_date}.pdf")

    # Generate AI insights
    insights = generate_insights(data)

    pdf = ReportPDF(report_date)
    pdf.set_auto_page_break(auto=True, margin=20)

    # --- PAGE 1: Summary + Executive Summary ---
    pdf.add_page()
    pdf.summary_box(data)
    pdf.executive_summary(insights.get("executive_summary", ""))
    pdf.what_this_means(insights.get("what_this_means", []))

    # --- Top Skills Career Guide (core advisory section) ---
    pdf.add_page()
    pdf.top_skills_with_context(insights.get("top_skills_insights", []))

    # --- Skill Progression Paths ---
    pdf.add_page()
    pdf.skill_progression_section(insights.get("skill_progression", []))

    # --- If/Then Guidance + Patterns ---
    pdf.if_then_guidance(insights.get("if_then_guidance", []))
    pdf.patterns_section(insights.get("patterns", []))

    # --- Learning Strategy ---
    pdf.add_page()
    pdf.learning_strategy(insights.get("learning_strategy", {}))

    # --- What to Ignore ---
    pdf.what_to_ignore_section(insights.get("what_to_ignore", []))

    # --- Real Talk / Tradeoffs ---
    pdf.tradeoffs_section(insights.get("tradeoffs", []))

    # --- 30-Day Action Plan ---
    pdf.add_page()
    pdf.action_plan(insights.get("action_plan", {}))

    # --- Role-Based Paths ---
    pdf.role_paths(insights.get("role_paths", []))

    # --- Supporting Data: Skills Table + Category Breakdown ---
    pdf.add_page()
    pdf.section_title("Skills Data Reference")
    pdf.skills_table(data.get("ranked_skills", []))
    pdf.add_page()
    pdf.section_title("Full Category Breakdown")
    pdf.category_breakdown(data.get("by_category", {}))

    pdf.output(output_path)

    # Clean up temp watermark file
    if pdf._watermark_path and os.path.exists(pdf._watermark_path):
        os.remove(pdf._watermark_path)

    print(f"[PDF] Report saved: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

def send_email(pdf_path: str, data: dict):
    """Send the PDF report via Resend."""
    api_key = os.getenv("RESEND_API_KEY")
    email_to = os.getenv("REPORT_EMAIL_TO")
    email_from = os.getenv("REPORT_EMAIL_FROM", "onboarding@resend.dev")

    if not api_key or not email_to:
        print("[WARN] RESEND_API_KEY or REPORT_EMAIL_TO not set - skipping email")
        return

    resend.api_key = api_key

    report_date = data.get("date", "today")
    total_jobs = data.get("total_jobs_analyzed", 0)
    top_skills = data.get("ranked_skills", [])[:5]
    top_list = ", ".join(s["name"] for s in top_skills)

    with open(pdf_path, "rb") as f:
        pdf_content = list(f.read())

    email_body = f"""<div style="font-family: Arial, sans-serif; max-width: 600px; background: #0a0a0a; color: #f0f0f0; padding: 24px;">
<h2 style="color: #00e5ff; margin-bottom: 4px;">Mind-Gather Daily Report</h2>
<p style="color: #646464; font-size: 13px;">{report_date} | {total_jobs} jobs analyzed</p>
<hr style="border: 1px solid #282828;">
<h3 style="color: #ffffff;">Today's Top 5 Skills</h3>
<ol style="font-size: 15px; line-height: 1.9; color: #f0f0f0;">"""

    for skill in top_skills:
        email_body += f'<li><strong style="color: #00e5ff;">{skill["name"]}</strong> <span style="color: #a0a0a0;">- {skill["pct_of_jobs"]}% of jobs ({skill["category_label"]})</span></li>'

    email_body += """</ol>
<p style="color: #646464; font-size: 13px;">Full advisory report attached. Includes AI-powered insights, action plans, and career path guidance.</p>
<hr style="border: 1px solid #282828;">
<p style="color: #646464; font-size: 11px;">Powered by Mind-Gather | Sources: Google Jobs, We Work Remotely, RemoteOK</p>
</div>"""

    try:
        result = resend.Emails.send({
            "from": email_from,
            "to": [email_to],
            "subject": f"Mind-Gather: Top skills today - {top_list} ({report_date})",
            "html": email_body,
            "attachments": [
                {
                    "filename": f"mind-gather-report-{report_date}.pdf",
                    "content": pdf_content,
                }
            ],
        })
        print(f"[Email] Sent to {email_to} (ID: {result.get('id', 'unknown')})")
    except Exception as e:
        print(f"[ERROR] Email failed: {e}")


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[ERROR] Input file not found: {INPUT_FILE}")
        print("Run analyze_skills.py first.")
        sys.exit(1)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    print(f"=== Generating Report for {data.get('date', 'unknown')} ===\n")

    pdf_path = generate_pdf(data)
    send_email(pdf_path, data)

    print(f"\n=== Report generation complete ===")


if __name__ == "__main__":
    main()
