"""Production line with scripted generator/checker: every branch is deterministic."""

from collections.abc import Iterator

from ai_gateway.application.errors import GenerationFailed
from ai_gateway.application.ports import GeneratedClip, Review
from ai_gateway.application.production import ProductionLine
from ai_gateway.domain.money import Money
from ai_gateway.domain.order import AttemptStatus, Order, OrderStatus
from ai_gateway.domain.video import VideoSpec
from tests.application.world import TARIFF, World
from tests.domain.factories import PROMPT


class ScriptedGenerator:
    """Each script item: 'ok' -> clip, 'fail' -> GenerationFailed."""

    def __init__(self, script: list[str]) -> None:
        self._script: Iterator[str] = iter(script)
        self.calls: list[str] = []

    async def generate(self, model: str, prompt: str, spec: VideoSpec) -> GeneratedClip:
        self.calls.append(model)
        if next(self._script, "ok") == "fail":
            raise GenerationFailed("provider timeout")
        return GeneratedClip(url=f"/media/{len(self.calls)}.mp4", local_path=None, latency_ms=1000)


class ScriptedChecker:
    def __init__(self, verdicts: list[bool]) -> None:
        self._verdicts = iter(verdicts)

    async def review(self, clip: GeneratedClip, prompt: str) -> Review:
        ok = next(self._verdicts, True)
        return Review(accepted=ok, note="clean" if ok else "hands deformed")


async def run(world: World, gen: ScriptedGenerator, checker: ScriptedChecker) -> Order:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    return await ProductionLine(world.service, gen, checker).run(order.id)


async def test_rejects_until_a_clip_is_accepted(world: World) -> None:
    order = await run(world, ScriptedGenerator([]), ScriptedChecker([False, False, True]))
    assert order.status is OrderStatus.ACCEPTED
    assert [a.status for a in order.attempts] == [
        AttemptStatus.REJECTED,
        AttemptStatus.REJECTED,
        AttemptStatus.ACCEPTED,
    ]


async def test_accepted_order_carries_video_and_notes(world: World) -> None:
    order = await run(world, ScriptedGenerator([]), ScriptedChecker([False, True]))
    first, second = order.attempts
    assert (first.note, second.note) == ("hands deformed", "clean")
    accepted = order.accepted_attempt()
    assert accepted is not None
    assert accepted.video_url == "/media/2.mp4"


async def test_provider_errors_are_free_and_the_line_keeps_going(world: World) -> None:
    order = await run(world, ScriptedGenerator(["fail", "ok"]), ScriptedChecker([True]))
    assert order.status is OrderStatus.ACCEPTED
    assert order.attempts[0].status is AttemptStatus.ERRORED
    assert order.spent() == Money.usd("0.40")


async def test_cap_reached_fails_the_order_and_customer_pays_nothing(world: World) -> None:
    order = await run(world, ScriptedGenerator([]), ScriptedChecker([False] * 100))
    assert order.status is OrderStatus.FAILED
    assert order.amount_due() == Money.zero()
    assert order.spent() <= TARIFF.spending_cap


async def test_finished_order_is_a_no_op_on_redelivery(world: World) -> None:
    gen = ScriptedGenerator([])
    order = await run(world, gen, ScriptedChecker([True]))
    again = await ProductionLine(world.service, gen, ScriptedChecker([])).run(order.id)
    assert again.status is OrderStatus.ACCEPTED
    assert len(gen.calls) == 1


class CrashingChecker:
    async def review(self, clip: GeneratedClip, prompt: str) -> Review:
        raise RuntimeError("ffmpeg not found")


async def test_crash_mid_attempt_fails_the_order_instead_of_hanging(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    result = await ProductionLine(world.service, ScriptedGenerator([]), CrashingChecker()).run(
        order.id
    )
    assert result.status is OrderStatus.FAILED
    assert result.amount_due() == Money.zero()
    [attempt] = result.attempts
    assert attempt.status is AttemptStatus.ERRORED
    assert attempt.note == "внутренняя ошибка: RuntimeError"
    assert (await world.service.get(order.id)).status is OrderStatus.FAILED


async def test_our_crash_does_not_count_against_the_model(world: World) -> None:
    order = await world.service.create("agency-1", TARIFF.code, PROMPT)
    ticket_model = (await world.service.start_attempt(order.id)).variant_id
    await world.service.fail(order.id, note="bug")
    [variant] = await world.states.hydrate(
        [v for v in world.tariffs.variants() if v.id == ticket_model]
    )
    assert variant.breaker.consecutive_failures == 0


async def test_fail_is_a_no_op_on_a_finished_order(world: World) -> None:
    order = await run(world, ScriptedGenerator([]), ScriptedChecker([True]))
    again = await world.service.fail(order.id, note="late crash")
    assert again.status is OrderStatus.ACCEPTED
    assert again.attempts[-1].note == "clean"
