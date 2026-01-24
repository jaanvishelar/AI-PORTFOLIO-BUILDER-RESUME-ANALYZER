import re
from collections import Counter

import PyPDF2

# basic stopwords list (expand if needed)
STOPWORDS = set("""
a about above after again against all am an and any are aren't as at be because been before being below between both but
by could couldn't did didn't do does doesn't doing don't down during each few for from further had hadn't has hasn't have
haven't having he he'd he'll he's her here here's hers herself him himself his how how's i i'd i'll i'm i've if in into is
isn't it it's its itself let's me more most mustn't my myself no nor not of off on once only or other ought our ours
ourselves out over own same shan't she she'd she'll she's should shouldn't so some such than that that's the their theirs
them themselves then there there's these they they'd they'll they're they've this those through to too under until up very was
wasn't we we'd we'll we're we've were weren't what what's when when's where where's which while who who's whom why why's with
won't would wouldn't you you'd you'll you're you've your yours yourself yourselves
""".split())

# small skills dictionary - expand as you learn
SKILLS_DB = [
    "python", "c++", "c", "java", "javascript", "html", "css", "flask", "django", "sql", "mysql",
    "postgresql", "mongodb", "pandas", "numpy", "scipy", "matplotlib", "react", "angular", "node",
    "git", "docker", "kubernetes", "aws", "azure", "gcp", "tensorflow", "pytorch", "opencv", "nlp",
    "spaCy", "machine learning", "deep learning", "power bi", "excel", "tableau", "c#", "php", "ruby"
]
# normalize lower for search
SKILLS_DB_LOWER = [s.lower() for s in SKILLS_DB]

def extract_text_from_pdf(pdf_path):
    """Return extracted text from a PDF file (best-effort)"""
    text = []
    try:
        with open(pdf_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text.append(page_text)
                except Exception:
                    continue
    except Exception as e:
        return ""
    return "\n".join(text)

def tokenize(text):
    # simple tokenizer: remove non-alphanumeric, split by whitespace
    t = re.sub(r"[^A-Za-z0-9+#\.\- ]+", " ", text)
    tokens = [w.lower() for w in t.split() if w.strip()]
    return tokens

def extract_skills_and_keywords(text, top_n=12):
    tokens = tokenize(text)
    # count frequency excluding stopwords and numbers
    words = [w for w in tokens if w not in STOPWORDS and not w.isnumeric() and len(w) > 1]
    ctr = Counter(words)
    most_common = [w for w, _ in ctr.most_common(top_n)]
    # detect skills by matching tokens to SKILLS_DB_LOWER
    found_skills = sorted({s for s in SKILLS_DB_LOWER if any(s in w for w in words)}, key=lambda x: x)
    return found_skills, most_common
