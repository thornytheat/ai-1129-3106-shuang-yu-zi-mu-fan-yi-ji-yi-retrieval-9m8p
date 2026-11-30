from dataclasses import dataclass
from .contracts import RequestError,ReuseApplication
from .parsing import tokenize,typed,instant,fragments,MAX_TEXT

FIELD_RULES={'language': ('text', '译入语言'),
 'source': ('text', '原句'),
 'speaker': ('text', '说话方式'),
 'duration': ('int', '屏显毫秒'),
 'cps': ('int', '每秒字数上限')}
BUSINESS_LIMITS={'duration': (1, 18000), 'cps': (1, 70)}


@dataclass(frozen=True)
class Field:
    kind: str
    title: str
    limits: tuple | None

    def clean(self,reuse_proposal):
        value=typed(reuse_proposal,self.kind)
        if not self.limits:
            return value
        minimum,maximum=self.limits
        if value<minimum or value>maximum:
            raise ValueError(f'{self.title}不在 {minimum}–{maximum} 范围内')
        return value


FORM={code:Field(*rule,BUSINESS_LIMITS.get(code)) for code,rule in FIELD_RULES.items()}


def parse(body):
    if not isinstance(body,dict):
        raise RequestError(dict(request='查询单必须为对象'))
    invalid={}
    raw=body.get('text','')
    k=body.get('top_k',8)
    if not isinstance(raw,str) or len(raw)>MAX_TEXT:
        invalid['text']='关键词字数超限'
    if type(k) is not int or k<1 or k>30:
        invalid['top_k']='应为 1 至 30 的整数'
    try:
        timestamp=instant(body.get('as_of'))
    except ValueError as problem:
        invalid['as_of']=str(problem)
    supplied=body.get('criteria')
    if not isinstance(supplied,dict):
        raise RequestError({**invalid,'criteria':'查询表单缺失'})
    answers={}
    invalid.update({name:'未知业务条件' for name in sorted(supplied.keys()-FORM.keys())})
    for name,field in FORM.items():
        try:
            if name not in supplied:
                raise ValueError('缺少'+field.title)
            answers[name]=field.clean(supplied[name])
        except ValueError as issue:
            invalid[name]=str(issue)
    if invalid:
        raise RequestError(invalid)
    verify_business_fields(answers)
    return ReuseApplication(raw,timestamp,answers,tokenize(raw),k)


def describe_request(order):
    return {'text':order.text,'criteria':order.subtitle_constraints,'as_of':order.as_of.isoformat(),'top_k':order.top_k,
            'terms':[dict(term=reuse_proposal.term,offset=[reuse_proposal.start,reuse_proposal.end],excerpt=reuse_proposal.excerpt(order.text)) for reuse_proposal in order.terms]}

def verify_business_fields(business):
    invalid={}
    if not business['language'].split('-')[0].isalpha():
        invalid['language']='译入语言需填写语言名称或代码'
    if invalid:
        raise RequestError(invalid)
