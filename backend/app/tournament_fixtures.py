from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import models


def _create_match(db: Session, tournament: models.Tournament, fixture: models.TournamentFixture) -> None:
    if fixture.player_a_id is None or fixture.player_b_id is None:
        raise ValueError("A scheduled fixture must contain two registered players.")
    if db.scalar(select(models.Match.id).where(models.Match.fixture_id == fixture.id)):
        return
    player_a = db.get(models.Player, fixture.player_a_id)
    player_b = db.get(models.Player, fixture.player_b_id)
    if player_a is None or player_b is None:
        raise ValueError("Fixture player profile is missing.")
    db.add(models.Match(
        tournament_id=tournament.id,
        category=tournament.category,
        player_a=player_a.full_name,
        player_b=player_b.full_name,
        score_a=0,
        score_b=0,
        winner="",
        status="Scheduled",
        fixture_id=fixture.id,
    ))
    db.flush()


def _resolve_initial_fixture(
    db: Session,
    tournament: models.Tournament,
    fixture: models.TournamentFixture,
) -> None:
    players = [player_id for player_id in (fixture.player_a_id, fixture.player_b_id) if player_id is not None]
    if len(players) == 1:
        fixture.resolved = True
        fixture.winner_player_id = players[0]
    elif not players:
        fixture.resolved = True
    else:
        _create_match(db, tournament, fixture)


def _seed_positions(bracket_size: int) -> list[int]:
    positions = [1, 2]
    current_size = 2
    while current_size < bracket_size:
        next_size = current_size * 2
        positions = [
            position
            for seed in positions
            for position in (seed, next_size + 1 - seed)
        ]
        current_size = next_size
    return positions


def build_round_robin(
    db: Session,
    tournament: models.Tournament,
    seeded_player_ids: list[int],
) -> None:
    ring: list[int | None] = list(seeded_player_ids)
    if len(ring) % 2:
        ring.append(None)
    for round_number in range(1, len(ring)):
        for pair_index in range(len(ring) // 2):
            player_a_id = ring[pair_index]
            player_b_id = ring[-pair_index - 1]
            fixture = models.TournamentFixture(
                tournament_id=tournament.id,
                round_number=round_number,
                match_number=pair_index + 1,
                player_a_id=player_a_id,
                player_b_id=player_b_id,
            )
            db.add(fixture)
            db.flush()
            _resolve_initial_fixture(db, tournament, fixture)
        ring = [ring[0], ring[-1], *ring[1:-1]]


def build_single_elimination(
    db: Session,
    tournament: models.Tournament,
    seeded_player_ids: list[int],
) -> None:
    bracket_size = 1 << (len(seeded_player_ids) - 1).bit_length()
    player_by_seed = {seed: player_id for seed, player_id in enumerate(seeded_player_ids, start=1)}
    positions = _seed_positions(bracket_size)
    previous_round: list[models.TournamentFixture] = []

    for match_number in range(bracket_size // 2):
        fixture = models.TournamentFixture(
            tournament_id=tournament.id,
            round_number=1,
            match_number=match_number + 1,
            player_a_id=player_by_seed.get(positions[match_number * 2]),
            player_b_id=player_by_seed.get(positions[match_number * 2 + 1]),
        )
        db.add(fixture)
        db.flush()
        _resolve_initial_fixture(db, tournament, fixture)
        previous_round.append(fixture)

    round_number = 2
    while len(previous_round) > 1:
        next_round: list[models.TournamentFixture] = []
        for match_number in range(len(previous_round) // 2):
            source_a = previous_round[match_number * 2]
            source_b = previous_round[match_number * 2 + 1]
            fixture = models.TournamentFixture(
                tournament_id=tournament.id,
                round_number=round_number,
                match_number=match_number + 1,
                source_a_fixture_id=source_a.id,
                source_b_fixture_id=source_b.id,
            )
            db.add(fixture)
            db.flush()
            _resolve_from_sources(db, tournament, fixture, source_a, source_b)
            next_round.append(fixture)
        previous_round = next_round
        round_number += 1


def _resolve_from_sources(
    db: Session,
    tournament: models.Tournament,
    fixture: models.TournamentFixture,
    source_a: models.TournamentFixture,
    source_b: models.TournamentFixture,
) -> None:
    if source_a.resolved:
        fixture.player_a_id = source_a.winner_player_id
    if source_b.resolved:
        fixture.player_b_id = source_b.winner_player_id
    if not (source_a.resolved and source_b.resolved):
        return

    players = [player_id for player_id in (fixture.player_a_id, fixture.player_b_id) if player_id is not None]
    if len(players) == 1:
        fixture.resolved = True
        fixture.winner_player_id = players[0]
    elif not players:
        fixture.resolved = True
    else:
        _create_match(db, tournament, fixture)


def advance_elimination_winner(db: Session, fixture: models.TournamentFixture, winner_player_id: int) -> None:
    fixture.winner_player_id = winner_player_id
    fixture.resolved = True
    db.flush()
    queue = [fixture]

    while queue:
        resolved_source = queue.pop(0)
        children = db.scalars(select(models.TournamentFixture).where(
            or_(
                models.TournamentFixture.source_a_fixture_id == resolved_source.id,
                models.TournamentFixture.source_b_fixture_id == resolved_source.id,
            )
        ).order_by(models.TournamentFixture.round_number, models.TournamentFixture.match_number)).all()
        for child in children:
            source_a = db.get(models.TournamentFixture, child.source_a_fixture_id)
            source_b = db.get(models.TournamentFixture, child.source_b_fixture_id)
            if source_a is None or source_b is None:
                raise ValueError("Elimination fixture has a missing feeder match.")
            tournament = db.get(models.Tournament, child.tournament_id)
            if tournament is None:
                raise ValueError("Fixture tournament is missing.")
            _resolve_from_sources(db, tournament, child, source_a, source_b)
            if child.resolved:
                queue.append(child)


def fixture_response(db: Session, tournament: models.Tournament) -> dict:
    fixtures = db.scalars(select(models.TournamentFixture).where(
        models.TournamentFixture.tournament_id == tournament.id
    ).order_by(
        models.TournamentFixture.round_number,
        models.TournamentFixture.match_number,
    )).all()
    fixtures_by_id = {fixture.id: fixture for fixture in fixtures}
    player_ids = {
        player_id
        for fixture in fixtures
        for player_id in (fixture.player_a_id, fixture.player_b_id, fixture.winner_player_id)
        if player_id is not None
    }
    players = {
        player.id: player
        for player in db.scalars(select(models.Player).where(models.Player.id.in_(player_ids))).all()
    } if player_ids else {}
    entries = db.scalars(select(models.TournamentEntry).where(
        models.TournamentEntry.tournament_id == tournament.id,
        models.TournamentEntry.seed.is_not(None),
    ).order_by(models.TournamentEntry.seed)).all()
    seed_order = [
        {
            "seed": entry.seed,
            "player_id": entry.player_id,
            "player_name": players[entry.player_id].full_name,
        }
        for entry in entries
        if entry.player_id in players
    ]
    rows = []
    for fixture in fixtures:
        if fixture.resolved and fixture.player_a_id is None and fixture.player_b_id is None:
            continue
        match = db.scalar(select(models.Match).where(models.Match.fixture_id == fixture.id))
        rows.append({
            "id": fixture.id,
            "round_number": fixture.round_number,
            "match_number": fixture.match_number,
            "player_a": _fixture_side_label(fixture.player_a_id, fixture.source_a_fixture_id, fixtures_by_id, players),
            "player_b": _fixture_side_label(fixture.player_b_id, fixture.source_b_fixture_id, fixtures_by_id, players),
            "status": match.status if match else ("Bye" if fixture.winner_player_id else "Awaiting previous round"),
            "score_a": match.score_a if match else None,
            "score_b": match.score_b if match else None,
            "winner": match.winner if match else (players[fixture.winner_player_id].full_name if fixture.winner_player_id in players else ""),
        })
    matches = db.scalars(select(models.Match).where(
        models.Match.tournament_id == tournament.id
    )).all()
    can_regenerate = bool(fixtures) and all(
        match.fixture_id is not None and match.status == "Scheduled"
        for match in matches
    )
    return {
        "tournament_id": tournament.id,
        "fixture_format": tournament.fixture_format,
        "seed_order": seed_order,
        "fixtures": rows,
        "can_regenerate": can_regenerate,
        "seeding_engine": "OpenAI",
    }


def _fixture_side_label(
    player_id: int | None,
    source_fixture_id: int | None,
    fixtures_by_id: dict[int, models.TournamentFixture],
    players: dict[int, models.Player],
) -> str:
    if player_id is not None and player_id in players:
        return players[player_id].full_name
    if source_fixture_id is not None:
        source = fixtures_by_id.get(source_fixture_id)
        if source is not None and source.winner_player_id in players:
            return players[source.winner_player_id].full_name
        return f"Winner of round {source.round_number} match {source.match_number}" if source else "TBD"
    return "BYE"
