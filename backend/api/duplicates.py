"""The admin console's Duplicates page (AUTH-14, PRD 1.7, D5). Listings are shared, so every
decision here is the admin's (main.py; PRD S7) and applies to everyone's list:

- Possible duplicates (Near match): borderline pairs to merge or keep apart.
- Joined jobs: listings JAP joined from more than one posting, each posting with "Not the
  same job" to split it out. This used to sit in a job's drawer on Jobs, for the admin only;
  with the console apart from job seeking it lives here.
- Merge two listings by hand.
"""

import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from api.errors import ApiError
from api.listings import load_detail, platforms, postings_of
from auth.deps import AdminUser
from database import tenant
from database.models import Company, Listing, PossibleDuplicate, Posting
from database.session import Session
from pipeline.dedup import DedupConflict, decide_duplicate, merge_listings, split_posting
from pipeline.matching import refilter_users
from schemas.job import ATS
from schemas.listing import (
    DecisionIn,
    DuplicateOut,
    DuplicateSide,
    JoinedOut,
    JoinedPosting,
    ListingDetail,
    MergeIn,
    SplitOut,
)

router = APIRouter(prefix="/admin/duplicates", tags=["duplicates"])
JOINED_SHOWN = 100  # the newest joins; older ones have had their chance to be looked at


@router.get("", response_model=list[DuplicateOut])
async def duplicates(session: Session) -> list[DuplicateOut]:
    pairs = list(
        await session.scalars(
            select(PossibleDuplicate).where(
                PossibleDuplicate.decision == "open", PossibleDuplicate.kind == "listing"
            )
        )
    )
    ids = [i for d in pairs for i in (d.a_id, d.b_id)]
    found = {
        lst.id: lst for lst in await session.scalars(select(Listing).where(Listing.id.in_(ids)))
    }
    by_listing = await postings_of(session, ids)
    out: list[DuplicateOut] = []
    for d in pairs:
        a, b = found.get(d.a_id), found.get(d.b_id)
        if a is None or b is None:
            continue
        company = await session.get(Company, a.company_id)

        def side(lst: Listing) -> DuplicateSide:
            return DuplicateSide(
                id=lst.id,
                title=lst.title_display,
                platforms=platforms(by_listing[lst.id]),
                locations=lst.locations,
            )

        out.append(
            DuplicateOut(
                id=d.id,
                company=company.name if company else "",
                a=side(a),
                b=side(b),
                title_similarity=float(d.scores.get("title", 0)),
                description_similarity=float(d.scores.get("cosine", 0)),
            )
        )
    return out


@router.post("/{dup_id}", status_code=204)
async def decide(dup_id: uuid.UUID, body: DecisionIn, session: Session) -> None:
    try:
        pair = await session.get(PossibleDuplicate, dup_id)
        ids = [pair.a_id, pair.b_id] if pair is not None else []
        await decide_duplicate(session, dup_id, body.decision)
        await refilter_users(session, ids)
        await session.commit()
    except LookupError as exc:
        raise ApiError(404, "not_found", str(exc)) from exc
    except DedupConflict as exc:
        raise ApiError(409, "conflict", str(exc)) from exc


@router.get("/joined", response_model=list[JoinedOut])
async def joined(session: Session) -> list[JoinedOut]:
    """Listings with more than one posting, newest first, to undo a wrong join."""
    many = (
        select(Posting.listing_id)
        .where(Posting.listing_id.is_not(None))
        .group_by(Posting.listing_id)
        .having(func.count() > 1)
    )
    listings = list(
        await session.scalars(
            select(Listing)
            .where(Listing.id.in_(many))
            .order_by(Listing.created_at.desc())
            .limit(JOINED_SHOWN)
        )
    )
    by_listing = await postings_of(session, [lst.id for lst in listings])
    names = {
        c.id: c.name
        for c in await session.scalars(
            select(Company).where(Company.id.in_({lst.company_id for lst in listings}))
        )
    }
    return [
        JoinedOut(
            listing_id=lst.id,
            company=names.get(lst.company_id, ""),
            title=lst.title_display,
            postings=[
                JoinedPosting(
                    posting_id=p.id, source=ATS(p.source), title=p.title_raw, url=p.posting_url
                )
                for p in sorted(by_listing[lst.id], key=lambda p: (p.source, p.title_raw))
            ],
        )
        for lst in listings
    ]


@router.post("/postings/{posting_id}/split", response_model=SplitOut)
async def split(posting_id: uuid.UUID, session: Session) -> SplitOut:
    """Split this posting out of its listing (D5); remembered on later runs."""
    try:
        p = await session.get(Posting, posting_id)
        old = p.listing_id if p is not None else None
        listing_id = await split_posting(session, posting_id)
        # Both halves get their matched conditions, for everyone who has either.
        await refilter_users(session, [i for i in (old, listing_id) if i is not None])
        await session.commit()
    except LookupError as exc:
        raise ApiError(404, "not_found", str(exc)) from exc
    except DedupConflict as exc:
        raise ApiError(409, "conflict", str(exc)) from exc
    return SplitOut(listing_id=listing_id)


@router.post("/listings/{listing_id}/merge", response_model=ListingDetail)
async def merge(
    listing_id: uuid.UUID, body: MergeIn, admin: AdminUser, session: Session
) -> ListingDetail:
    """Merge the other listing into this one (D5); remembered on later runs."""
    try:
        await merge_listings(session, listing_id, body.other_listing_id)
        await refilter_users(session, [listing_id])
        await session.commit()
    except LookupError as exc:
        raise ApiError(404, "not_found", str(exc)) from exc
    except DedupConflict as exc:
        raise ApiError(409, "conflict", str(exc)) from exc
    await tenant.use(session, tenant.user(admin.id))
    return await load_detail(session, listing_id)
