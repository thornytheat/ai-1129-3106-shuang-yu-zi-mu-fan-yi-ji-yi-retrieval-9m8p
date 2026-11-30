from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class RetirementCandidate:
    """快照中一条可被下架的翻译记忆，按标识聚合全部版本。"""

    key: str
    revisions: tuple[int, ...]
    groups: tuple[str, ...]
    titles: tuple[str, ...]
    leader_of: tuple[str, ...]      # 以该记忆为首选（首位放行）的样单
    served_cases: tuple[str, ...]  # 放行结果中包含该记忆的样单
    needs_re_review: bool          # 多张样单共用同一首选，下架前必须重审

    @property
    def used(self):
        return bool(self.served_cases)

    @property
    def shared_leader(self):
        return self.needs_re_review

    def as_receipt(self):
        return {'id': self.key, 'revisions': list(self.revisions), 'groups': list(self.groups),
                'titles': list(self.titles), 'leader_of': list(self.leader_of),
                'served_cases': list(self.served_cases), 'used_by_served_case': self.used,
                'needs_re_review': self.needs_re_review}


@dataclass(frozen=True, slots=True)
class RetirementItem:
    key: str
    revisions: tuple[int, ...]
    reasons: tuple[str, ...]
    needs_re_review: bool
    affected_cases: tuple[str, ...]

    def as_receipt(self):
        return {'id': self.key, 'revisions': list(self.revisions), 'reasons': list(self.reasons),
                'needs_re_review': self.needs_re_review, 'affected_cases': list(self.affected_cases)}


@dataclass(frozen=True, slots=True)
class CaseHits:
    key: str
    label: str
    served: bool
    hits: tuple[str, ...]
    snapshot_stamp: str
    isolated: tuple[str, ...]

    def as_receipt(self):
        return {'case': self.key, 'label': self.label, 'served': self.served,
                'qualified_hits': list(self.hits), 'snapshot_stamp': self.snapshot_stamp,
                'isolated_ids': list(self.isolated)}


@dataclass(frozen=True, slots=True)
class RetirementPlan:
    quota: int
    cutoff: int
    baseline_stamp: str
    plan_stamp: str
    retired: tuple[RetirementItem, ...]
    retained: tuple[RetirementCandidate, ...]
    skipped: tuple[RetirementCandidate, ...]
    baseline_hits: tuple[CaseHits, ...]
    trial_hits: tuple[CaseHits, ...]
    blocked: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def as_receipt(self):
        return {'quota': self.quota, 'cutoff': self.cutoff, 'baseline_snapshot_stamp': self.baseline_stamp,
                'plan_stamp': self.plan_stamp,
                'summary': {'requested': self.quota, 'planned': len(self.retired),
                            'shortfall': max(0, self.quota - len(self.retired)),
                            're_review_required': sum(item.needs_re_review for item in self.retired),
                            'retained_visible': len(self.retained), 'skipped_unsafe': len(self.skipped)},
                'retirement_list': [item.as_receipt() for item in self.retired],
                'retained': [candidate.as_receipt() for candidate in self.retained],
                'skipped': [candidate.as_receipt() for candidate in self.skipped],
                'baseline_hits': [hits.as_receipt() for hits in self.baseline_hits],
                'trial_hits': [hits.as_receipt() for hits in self.trial_hits],
                'blocked_removals': list(self.blocked)}
