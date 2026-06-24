"""Per-agent memory must be private — no cross-agent reads (PRD §11, §17)."""

from __future__ import annotations

from ass_sim.memory import MemoryConfig, MemoryStore


def test_recall_never_returns_another_agents_memory():
    store = MemoryStore()
    a = store.register("a1")
    b = store.register("a2")
    a.ltm.add("a7 betrayed me on the grain deal", tick=1)
    b.ltm.add("the moon is bright tonight werewolf hunt", tick=1)
    hits = a.ltm.recall("werewolf hunt moon", current_tick=2, k=5)
    assert all("werewolf hunt" not in record.text for record in hits)
    assert len(b.ltm) == 1 and len(a.ltm) == 1


def test_memory_instances_are_not_shared():
    store = MemoryStore()
    a = store.register("a1")
    b = store.register("a2")
    assert a.ltm is not b.ltm
    assert a.stm is not b.stm


def test_recall_ranks_relevant_episode_first():
    store = MemoryStore()
    a = store.register("a1")
    a.ltm.add("a7 betrayed me by defecting", tick=1)
    a.ltm.add("the weather was sunny", tick=2)
    hits = a.ltm.recall("who betrayed me", current_tick=3, k=1)
    assert "betrayed" in hits[0].text


def test_no_memory_ablation_disables_both_tiers():
    store = MemoryStore(MemoryConfig(enable_ltm=False, enable_stm=False))
    mem = store.register("a1")
    assert mem.ltm is None and mem.stm is None


def test_unregistered_agent_raises():
    store = MemoryStore()
    try:
        store.get("ghost")
    except KeyError:
        return
    raise AssertionError("expected KeyError for unregistered agent")
