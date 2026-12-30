#!/usr/bin/env python3
"""Fetch public FCC pools, keep drawing questions, validate coverage before installation."""
import json, re, subprocess, tempfile, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parent
DEST=ROOT/'pools'
BASE='https://raw.githubusercontent.com/ullbergm/fcc-commercial-trainer/main/'

def fetch(urls, path, pdf=False):
    for url in urls:
        try:
            subprocess.run(['curl','--fail','--location','--silent','--show-error','--retry','2','--connect-timeout','15','--max-time','120',url,'-o',str(path)],check=True)
            data=path.read_bytes()
            if (pdf and data.startswith(b'%PDF-')) or (not pdf and len(data)>1000): return
        except (OSError,subprocess.CalledProcessError): pass
    raise RuntimeError('Unable to download '+str(path.name))

def parse(raw, element):
    raw=raw.replace('\uf070','π').replace('\uf06d','μ').replace('\uf057','Ω')
    if element==9:
        raw=raw.replace('36D1Which','36D1 Which').replace('34D4 How can reception of certain NAVTEX broadcasts be prevented?','36D4 How can reception of certain NAVTEX broadcasts be prevented?')
    idpat=r'3-\d+[A-Z][1-6]' if element==3 else r'\d+[A-Z][1-6]'
    keypat=rf'({idpat})\s*[:–-]?\s+([A-D])\b'
    keys={m[1]:m[2] for m in re.finditer(keypat,raw)}
    if element==3:
        for line in raw.split('\n'):
            if 'Answer Key' in line:
                for m in re.finditer(r'(?<![\w-])(\d+[A-Z][1-6])\s*:\s*([A-D])\b',line): keys['3-'+m[1]]=m[2]
    cards={}; current=None; last=None; page=1
    def save():
        if current:
            if current['id'] in cards: raise ValueError('Duplicate question '+current['id'])
            cards[current['id']]=current
    for line in raw.split('\n'):
        if '\f' in line:
            page+=line.count('\f'); line=line.replace('\f','')
        if re.search(r'Answer Key|^\s*Answers\s*:',line):
            save(); current=None; last=None; continue
        if re.match(r'^\s*(?:20\d\d FCC Commercial Element|FCC (?:Commercial )?Element|FCC . Element-9|SUBELEMENT\b|Key Topic\b|Section-[A-Z]\b|GMDSS-STCW|Page ?\d+\s*$|End of Proposed)',line,re.I):
            save(); current=None; last=None; continue
        if re.match(r'^\s*-\s*\d+\s*-\s*$',line) or not line.strip(): continue
        q=re.match(rf'^\s*({idpat})\s+(.*)$',line)
        if q:
            save(); current={'id':q[1],'page':page,'question':q[2],'choices':{}}; last=None; continue
        if not current: continue
        line=line.strip()
        expected=next((x for x in 'ABCD' if x not in current['choices']),None)
        matches=[m for m in re.finditer(r'(^|\s{2,})([A-D])([.),]\s*|\s+)',line) if any(x in m[3] for x in '.,)') or (m.start()==0 and m[2]==expected)]
        head=line[:matches[0].start()+len(matches[0][1])].strip() if matches else line
        if head:
            if last: current['choices'][last]+=' '+head
            else: current['question']+=' '+head
        for i,m in enumerate(matches):
            end=matches[i+1].start()+len(matches[i+1][1]) if i+1<len(matches) else len(line)
            last=m[2]; current['choices'][last]=line[m.end():end].strip()
    save()
    return cards,keys

def tidy(s): return re.sub(r'\s+',' ',s).strip()

def main():
    DEST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=pathlib.Path(tmp)
        # The converted bank is used as a second source for non-drawing cards.
        js=tmp/'questions.js'; fetch([BASE+'data/questions.js'],js)
        text=js.read_text(); bank=json.loads(text.split('const QUESTION_BANK = ',1)[1].strip().rstrip(';'))
        for e,total in [(3,600),(9,300)]:
            print(f'Preparing Element {e} ...',flush=True)
            txt=tmp/f'el{e}.txt'; pdf=tmp/f'el{e}.pdf'
            fetch([BASE+f'pools/el{e}.txt'],txt)
            fetch([BASE+f'pools/el{e}.pdf',f'https://www.fcc.gov/sites/default/files/Element%20{e}_0.pdf'],pdf,True)
            parsed,keys=parse(txt.read_text(),e)
            converted={x['id']:x for x in bank if x['section']==e}
            out=[]
            for localid,letter in keys.items():
                id=localid if e==3 else '9-'+localid
                q=converted.get(id); p=parsed.get(localid)
                if q:
                    if 'ABCD'[q['answer']]!=letter: raise ValueError('Answer key mismatch: '+id)
                    question=q['question']; choices=q['choices']; page=int(q['page'])
                elif p:
                    question=tidy(p['question']); choices=[tidy(p['choices'].get(x,'')) for x in 'ABCD']; page=p['page']
                else: raise ValueError('Missing question '+id)
                if not question or len(choices)!=4 or not all(choices): raise ValueError('Incomplete question '+id)
                out.append(dict(id=id,question=question,choices=choices,answer=letter+'. '+choices['ABCD'.index(letter)],page=page,figure=(q is None) or bool(re.search(r'\bFig(?:ure)?s?\.?\s*[0-9]', ' '.join([question]+choices),re.I))))
            out.sort(key=lambda q:tuple(map(int,re.findall(r'\d+',q['id']))))
            topics={}
            for q in out:
                topic=int(re.findall(r'\d+',q['id'])[1]); topics.setdefault(topic,[]).append(q)
            if len(out)!=total or set(topics)!=set(range(1,total//6+1)) or any(len(v)!=6 for v in topics.values()): raise ValueError(f'Element {e}: expected {total} questions in groups of six; found {len(out)}.')
            (DEST/f'el{e}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
            (DEST/f'el{e}.pdf').write_bytes(pdf.read_bytes())
            print(f'Element {e}: validated {len(out)} unique questions; {sum(q["figure"] for q in out)} figure references.',flush=True)
    print('Both pools prepared. Total: 900 questions.')
if __name__=='__main__':
    try: main()
    except Exception as e: sys.exit('SETUP FAILED: '+str(e))
