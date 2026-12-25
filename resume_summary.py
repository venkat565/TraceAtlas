import re


def resume_summary(question, library):
    if not (re.search(r"\b(summari[sz]e|summary)\b", question, re.I)
            and re.search(r"\b(r[eé]sum[eé]s?|cv)\b", question, re.I)):
        return
    limit = re.search(r"(\d+)\s*[- ]?words?\b", question, re.I)
    budget = min(500, int(limit[1])) if limit else 100
    with library.lock:
        docs = library.db.execute("SELECT name,body FROM docs ORDER BY name").fetchall()
    candidates = [(n,b) for n,b in docs if re.search(r"r[eé]sum[eé]|\bcv\b", n.replace('_',' '), re.I)]
    if len(docs) == 1 and not candidates:
        candidates = docs
    specific = [d for d in candidates if d[0].lower() in question.lower()]
    best = None
    for name, body in specific or candidates:
        text = re.sub(r"(?<=\w)- +(?=[a-z])", "-", " ".join(body.split()))
        profile = re.search(r"\b(?:PROFILE|PROFESSIONAL SUMMARY|SUMMARY|OBJECTIVE)\b[:. ]*(.*?)(?=\b(?:TECHNICAL SKILLS|SKILLS|EDUCATION|PROJECTS|EXPERIENCE)\b|$)", text)
        sentences = re.split(r"(?<=[.!?])\s+", profile[1] if profile else text)
        if profile:
            sentences += re.findall(r"\b(?:Built|Developed|Implemented|Evaluated|Performed|Wrote|Created|Designed|Led|Managed|Improved)\b[^.!?]{20,350}\.", text[profile.end():])
        choices = {0: (0, [])}
        for i, sentence in enumerate(dict.fromkeys(sentences)):
            size = len(sentence.split())
            if size < 5 or '@' in sentence or '|' in sentence:
                continue
            weight = 1000 if i == 0 else max(1, 30-i)
            for count, (score, lines) in list(choices.items()):
                total = count + size
                if total <= budget and score + weight > choices.get(total, (-1,))[0]:
                    choices[total] = score + weight, lines + [sentence]
        count = max(choices, key=lambda k: (choices[k][0] >= 1000, k, choices[k][0]))
        score, lines = choices[count]
        if lines and (best is None or (score >= 1000,count,score) > best[0]):
            best = ((score >= 1000,count,score), name, lines)
    if best:
        _, name, lines = best
        hits = [dict(source=name, section="Resume excerpt", chunk=i, text=line)
                for i,line in enumerate(lines,1)]
        return dict(answer=" ".join(lines), mode="Resume summary", hits=hits,
                    warning=f"Source: {name} ({best[0][1]} words). To select another version, include its full filename.")
