from ..segment_request.service import tokenize, fragments
from collections import Counter
from math import log1p
import re
import unicodedata


def lexical(request, records):
    if not request.terms:
        return {}
    required=Counter(span.term for span in request.terms)
    query_phrase=fragments(request.text.strip())[0]
    scores={}
    for record in records:
        title=Counter(token.term for token in tokenize(record.title))
        body=Counter(token.term for token in tokenize(record.index_text))
        matched=required.keys() & (title.keys()|body.keys())
        if not matched:
            continue
        exact=bool(query_phrase and query_phrase in fragments(record.index_text)[0])
        cover=sum(min(required[t],title[t]+body[t]) for t in sorted(matched))/sum(required.values())
        specificity=sum(1/(1+log1p(body[t])) for t in sorted(matched) if title[t])/len(required)
        scores[record.key]=cover+.35*specificity+.25*exact
    return scores


def markers(text):
    return Counter(re.findall(r'\{[a-z][a-z_0-9]*\}',text))


def words(value):
    return re.findall(r'\{\w+\}|\w+',unicodedata.normalize('NFKC',value).casefold())


def edit_gap(left,right):
    previous=list(range(len(right)+1))
    for i,first in enumerate(left,1):
        current=[i]
        for j,second in enumerate(right,1):
            substitute=2 if first.startswith('{') or second.startswith('{') else 1
            current.append(min(current[-1]+1,previous[j]+1,previous[j-1]+(substitute if first!=second else 0)))
        previous=current
    return previous[-1]


def signal(memory,request,world):
    asked,original=words(request['source']),words(memory['source'])
    similarity=max(0,1-edit_gap(asked,original)/max(1,len(asked),len(original)))
    return similarity,{'matched_source':memory['source'],'edit_similarity':similarity,'source_markers':dict(markers(memory['source'])),'target_markers':dict(markers(memory['translation']))}
