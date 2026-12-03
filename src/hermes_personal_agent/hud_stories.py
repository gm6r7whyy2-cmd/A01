"""Collect publisher-attributed video and reply citations from regional news articles."""
import re
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, parse_qs
from urllib.request import Request, urlopen

PUBLISHERS = {'kun.uz','gazeta.uz','www.gazeta.uz'}
POLITICS = re.compile(r'prezident|vazir|tramp|trump|mirziyoyev|to.qayev|putin|zelenski|summit|sammit|nato|sanksiya|diplomat|sulh|hukumat|parlament|javob', re.I)
REPLY = re.compile(r'\bjavob(?:an| berdi| qaytardi)|\bin response to\b|\bв ответ на\b',re.I)


class References(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base=base
        self.in_p=False
        self.words=[]
        self.links=[]
        self.replies=[]
        self.video=''

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='p':
            self.in_p=True
            self.words=[]
            self.links=[]
        if tag=='a' and self.in_p:
            link=urljoin(self.base,attrs.get('href') or '')
            if urlsplit(link).hostname in PUBLISHERS:
                self.links.append(link.split('#')[0].split('?')[0].rstrip('/'))
        if (tag=='iframe' or (tag=='a' and self.in_p)) and not self.video:
            url=urljoin(self.base,attrs.get('src' if tag=='iframe' else 'href') or '')
            parsed=urlsplit(url)
            if parsed.hostname in ('www.youtube.com','youtube.com','www.youtube-nocookie.com','youtu.be'):
                if parsed.hostname!='youtu.be' and parsed.path!='/watch' and not parsed.path.startswith(('/embed/','/shorts/','/live/')):
                    return
                code=(parse_qs(parsed.query).get('v') or [parsed.path.rsplit('/',1)[-1]])[0]
                if re.fullmatch('[A-Za-z0-9_-]{11}',code):
                    self.video='https://www.youtube.com/watch?v='+code

    def handle_data(self,text):
        if self.in_p:self.words.append(text)

    def handle_endtag(self,tag):
        if tag!='p' or not self.in_p:return
        self.in_p=False
        text=' '.join(' '.join(self.words).split())
        # Only a single referenced story in the same sentence as explicit reply wording.
        if len(set(self.links))==1 and REPLY.search(text) and len(re.split(r'[.!?]\s+',text))==1:
            self.replies.append({'url':self.links[0],'evidence':text[:650]})


@lru_cache(maxsize=200)
def article_media(url):
    if urlsplit(url).hostname not in PUBLISHERS:return {}
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; Yordamchi-HUD/1.0)'}),timeout=4) as reply:
        if urlsplit(reply.url).hostname not in PUBLISHERS:return {}
        page=reply.read(650_000).decode('utf-8',errors='replace')
    parser=References(url)
    parser.feed(page)
    return {'video_url':parser.video,'reply_refs':parser.replies[:4]}
