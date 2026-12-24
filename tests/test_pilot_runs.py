"""Online runs: privacy, token limits, cost, repeat runs, and the pilot files."""

import copy
import http.server
import json
import threading

import pytest

from sikkha_arena import loader
from sikkha_arena.adapters.base import Adapter, Reply
from sikkha_arena.adapters.mock import MockOracle
from sikkha_arena.adapters.openai_compat import PRESETS, OpenAICompatAdapter
from sikkha_arena.calibration import run_calibration
from sikkha_arena.cli import main
from sikkha_arena.harness import BudgetReached, run
from sikkha_arena.judge import Judge
from sikkha_arena.leaderboard import build_rows, to_markdown
from sikkha_arena.loader import COLLEGE_PATH, DEV_PATH, load_jsonl, split_files, write_jsonl
from sikkha_arena.pilot import COUNTS, PILOT_SETS, SETS, check_pilot, set_file
from sikkha_arena.settings import MAX_TOKENS


class Server:
    """A local stand-in for OpenRouter that records what it was sent."""

    def __init__(self):
        self.sent, self.headers, self.replies = [], [], []
        self.zdr = [{"model_id": "lab/good", "supported_parameters": ["max_tokens"]}]
        self.list_status = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                status = outer.list_status.pop(0) if outer.list_status else 200
                self._send(status, {"data": outer.zdr})

            def do_POST(self):
                size = int(self.headers["Content-Length"])
                outer.sent.append(json.loads(self.rfile.read(size)))
                outer.headers.append(dict(self.headers))
                self._send(*(outer.replies.pop(0) if outer.replies else (200, answer("উত্তর: ক"))))

            def _send(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


def answer(text, finish="stop", **usage):
    usage = {
        "prompt_tokens": 100,
        "completion_tokens": 50,
        "completion_tokens_details": {"reasoning_tokens": 30},
        "cost": 0.01,
        **usage,
    }
    return {
        "model": "lab/good-1",
        "choices": [{"message": {"content": text}, "finish_reason": finish}],
        "usage": usage,
        "openrouter_metadata": {
            "endpoints": {
                "available": [
                    {"provider": "Other", "selected": False},
                    {"provider": "SafeHost", "selected": True},
                ]
            }
        },
    }


@pytest.fixture
def server(monkeypatch):
    s = Server()
    monkeypatch.setitem(PRESETS, "openrouter", {"base_url": s.url, "key_env": "OPENROUTER_API_KEY"})
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setattr("sikkha_arena.adapters.openai_compat.time.sleep", lambda _: None)
    yield s
    s.http.shutdown()
    s.http.server_close()


def _openrouter(**kwargs):
    return OpenAICompatAdapter.from_preset("openrouter", "lab/good", **kwargs)


def _mcqs(path, n=4, split="dev"):
    items = [i for i in load_jsonl(DEV_PATH) if i["task_type"] == "mcq"][:n]
    write_jsonl(path, [{**i, "split": split} for i in items])
    return path


class Remote(Adapter):
    """Pretends to be online, without a network."""

    name = "remote"
    base_url = "https://api.example.test/v1"

    def __init__(self, no_retention=True, cost=0.01):
        self.no_retention = no_retention
        self.cost = cost
        self.asked = 0

    def generate(self, messages, meta=None):
        return self.complete(messages, meta).text

    def complete(self, messages, meta=None):
        self.asked += 1
        return Reply("উত্তর: ক", {} if self.cost is None else {"cost_usd": self.cost})


def test_openrouter_asks_for_no_retention_and_drops_unsupported_temperature(server):
    model = _openrouter()
    model.prepare()
    reply = model.complete([{"role": "user", "content": "x"}])
    sent = server.sent[0]
    assert sent["provider"] == {
        "require_parameters": True,
        "data_collection": "deny",
        "zdr": True,
    }
    assert "temperature" not in sent
    assert sent["max_tokens"] == MAX_TOKENS
    assert reply.usage["cost_usd"] == 0.01
    assert reply.usage["reasoning_tokens"] == 30
    assert reply.usage["provider"] == "SafeHost"


def test_temperature_zero_is_sent_when_the_model_accepts_it(server):
    server.zdr[0]["supported_parameters"].append("temperature")
    server.list_status = [503, 503]  # a slow or busy list is asked again
    model = _openrouter()
    model.prepare()
    model.complete([])
    assert server.sent[0]["temperature"] == 0.0


def test_a_model_without_a_private_endpoint_is_refused_before_any_question(server, tmp_path):
    server.zdr = []
    with pytest.raises(ValueError, match="zero-retention"):
        run(_mcqs(tmp_path / "q.jsonl"), _openrouter(), tmp_path / "out")
    assert server.sent == []


def test_another_address_does_not_inherit_the_openrouter_promise(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    model = _openrouter(base_url="https://elsewhere.example/v1")
    assert model.no_retention is False
    assert _openrouter(allow_retention=True).no_retention is False


def test_an_answer_cut_off_by_the_limit_is_wrong_and_counted(server, tmp_path):
    server.replies = [(200, answer("", "length")), (200, answer("<think>hmm", "length"))]
    s = run(_mcqs(tmp_path / "q.jsonl", 2), _openrouter(), tmp_path / "out", workers=1)
    assert s["n_errors"] == 0
    assert s["overall_pct_marks"] == 0
    assert s["usage"]["model"]["cut_off"] == 2


def test_errors_inside_a_200_reply(server):
    server.replies = [
        (200, {"error": {"code": 502, "message": "busy"}}),
        (529, {}),
        (200, answer("ঠিক")),
        (200, {"error": {"code": 402, "message": "no credit"}}),
    ]
    assert _openrouter().generate([]) == "ঠিক"
    with pytest.raises(RuntimeError, match="no credit"):
        _openrouter().generate([])
    assert len(server.sent) == 4


def test_private_questions_need_permission_and_a_no_retention_endpoint(tmp_path):
    path = _mcqs(tmp_path / "copy.jsonl", split="pilot-private")
    keeps, safe = Remote(no_retention=False), Remote()
    with pytest.raises(ValueError, match="may keep"):
        run(path, keeps, tmp_path / "a", send_private=True)
    with pytest.raises(ValueError, match="--send-private"):
        run(path, safe, tmp_path / "b")
    judge = Remote(no_retention=False)
    judge.name = "judge"
    with pytest.raises(ValueError, match="may keep"):
        run(path, MockOracle(), tmp_path / "c", judge=Judge(judge), send_private=True)
    assert keeps.asked == safe.asked == judge.asked == 0
    summary = run(path, safe, tmp_path / "d", send_private=True)
    assert not any("keep them" in r for r in summary["threshold"]["reasons"])


def test_private_items_are_recognised_after_their_split_label_is_lost(tmp_path, monkeypatch):
    monkeypatch.setattr(loader, "PRIVATE_DIR", tmp_path / "private")
    _mcqs(tmp_path / "private" / "pilot" / "physics-ssc.jsonl")
    with pytest.raises(ValueError, match="may keep"):
        run(_mcqs(tmp_path / "q.jsonl"), Remote(no_retention=False), tmp_path / "out")


def test_calibration_will_not_send_private_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(loader, "PRIVATE_DIR", tmp_path / "private")
    items = load_jsonl(_mcqs(tmp_path / "private" / "x.jsonl"))
    sheet = tmp_path / "sheet.csv"
    sheet.write_text(f"item_id,human_score\n{items[0]['id']},1\n", encoding="utf-8")
    judge = Remote(no_retention=False)
    with pytest.raises(ValueError, match="may keep"):
        run_calibration(sheet, Judge(judge), send_private=True)
    assert judge.asked == 0


def test_max_cost_stops_saves_and_continues(tmp_path):
    path, out = _mcqs(tmp_path / "q.jsonl", 6), tmp_path / "out"
    with pytest.raises(BudgetReached, match="saved"):
        run(path, Remote(), out, workers=1, max_cost=0.02)
    saved = len(load_jsonl(out / "predictions.jsonl"))
    assert 2 <= saved < 6
    assert not (out / "summary.json").exists()
    model = Remote()
    summary = run(path, model, out, workers=1, max_cost=1)
    assert model.asked == 6 - saved
    assert summary["usage"]["model"]["calls"] == 6
    assert summary["usage"]["cost_usd_with_retries"] == pytest.approx(0.06)
    assert summary["cost_usd_this_command"] == pytest.approx(0.01 * (6 - saved))


def test_max_cost_stops_when_the_server_reports_no_cost(tmp_path):
    with pytest.raises(BudgetReached, match="does not report cost"):
        run(
            _mcqs(tmp_path / "q.jsonl", 6), Remote(cost=None), tmp_path / "o", workers=1, max_cost=5
        )


def test_repeat_runs_are_averaged(tmp_path, capsys):
    assert main(["run", "--model", "mock-oracle", "--runs", "3", "--out", str(tmp_path)]) == 0
    folder = tmp_path / "dev__mock-oracle__none"
    files = [folder / "summary.json", *(folder / f"run-{n}" / "summary.json" for n in (2, 3))]
    runs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    assert [r["run_number"] for r in runs] == [1, 2, 3]
    for r, pct, cost in zip(runs, (70, 80, 90), (0.1, 0.2, 0.3), strict=True):
        r["overall_pct_marks"] = pct
        r["usage"] = {"model": {"cost_usd": cost, "calls_without_cost": 0}}
    old = {**runs[0], "overall_pct_marks": 0, "data_sha256_of_item_hashes": "old"}
    old["timestamp_utc"] = "2020-01-01T00:00:00+00:00"
    (row,) = build_rows([old, *runs], "dev")
    assert (row["overall_no_mcp"], row["n_runs"]) == (80, 3)
    assert row["cost_usd_per_run"] == pytest.approx(0.2)
    assert "0.2000" in to_markdown([row], "dev")


def _pilot_paths(tmp_path):
    paths = {"pilot-public": tmp_path / "public", "pilot-private": tmp_path / "private"}
    for path in paths.values():
        path.mkdir()
    return paths


def _full_set():
    """Fifty valid HSC physics items, in the numbers and balance the plan asks for."""
    college = [i for i in load_jsonl(COLLEGE_PATH) if i["subject"] == "physics"]
    level = ["easy"] * 15 + ["medium"] * 22 + ["hard"] * 13
    wanted = [(s, t) for s, c in COUNTS.items() for t, n in c.items() for _ in range(n)]
    items = []
    for n, (split, task) in enumerate(wanted):
        item = copy.deepcopy(next(i for i in college if i["task_type"] == task))
        chapter, paper = n // 2 % 3 + 1, n % 2 + 1
        item.update(
            id=f"bebench-phy-c11-12-{n + 101}",
            split=split,
            question=f"{item['question']} ({n})",
            difficulty=level[n],
            paper=paper,
            class_level=[10 + paper],
            topic_id=f"nctb:phy:c11-12:bn:ch{chapter:02d}:t01",
            verified=True,
            review={"reviewers": [{"name": "a"}, {"name": "b"}], "final_verdict": "accept"},
        )
        item["chapter"]["number"] = chapter
        if task == "mcq":
            item["answer_key"]["label"] = "কখগঘ"[n % 4]
        items.append(item)
    return items


def _write_set(paths, items, name="physics-hsc"):
    for split, path in paths.items():
        write_jsonl(path / f"{name}.jsonl", [i for i in items if i["split"] == split])


def test_a_finished_pilot_set_passes(tmp_path, monkeypatch):
    monkeypatch.setattr("sikkha_arena.pilot.check_items", lambda items: (0, []))
    paths = _pilot_paths(tmp_path)
    _write_set(paths, _full_set())
    report = check_pilot(["physics-hsc"], paths)
    assert report["errors"] == []
    assert report["sets"]["physics-hsc"]["gaps"] == []


def test_pilot_check_reports_mistakes_and_gaps(tmp_path, monkeypatch):
    monkeypatch.setattr("sikkha_arena.pilot.check_items", lambda items: (0, []))
    paths = _pilot_paths(tmp_path)
    items = _full_set()[:12]
    items[10]["question"] = items[0]["question"]  # the private copy of a public one
    _write_set(paths, items)
    _write_set(paths, items[4:5], "civics-hsc")
    (paths["pilot-public"] / "notes.jsonl").write_text("", encoding="utf-8")
    report = check_pilot(["physics-hsc", "civics-hsc"], paths)
    text = "\n".join(report["errors"])
    assert "repeats the question" in text
    assert "already used" in text
    assert "is not civics_good_governance" in text
    assert "notes.jsonl is not a pilot set" in text
    assert "pilot-private mcq: 2 of 24" in report["sets"]["physics-hsc"]["gaps"]


def test_pilot_check_command_with_no_questions_yet(capsys):
    assert main(["pilot-check"]) == 0
    out = capsys.readouterr().out
    assert [name for name in SETS if name in out] == list(PILOT_SETS)
    assert main(["pilot-check", "--complete"]) == 1


def test_applying_reviews_keeps_the_pilot_sets_in_their_files(tmp_path, monkeypatch):
    paths = _pilot_paths(tmp_path)
    items = _full_set()[:4]
    write_jsonl(tmp_path / "public" / "a.jsonl", items[:3])
    write_jsonl(tmp_path / "public" / "b.jsonl", items[3:])
    monkeypatch.setitem(loader.SPLIT_PATHS, "pilot-public", paths["pilot-public"])
    sheet = tmp_path / "sheet.csv"
    sheet.write_text("id\n", encoding="utf-8")
    assert main(["review-apply", str(sheet), "--split", "pilot-public"]) == 0
    assert [i["id"] for i in load_jsonl(tmp_path / "public" / "a.jsonl")] == [
        i["id"] for i in items[:3]
    ]
    assert len(load_jsonl(tmp_path / "public" / "b.jsonl")) == 1


def test_sets_for_after_the_pilot_stay_out_of_pilot_runs(tmp_path):
    paths = _pilot_paths(tmp_path)
    private = paths["pilot-private"]
    later = set_file(private, "chemistry-ssc")
    assert later == private / "next" / "chemistry-ssc.jsonl"
    assert set_file(private, "physics-ssc") == private / "physics-ssc.jsonl"
    _mcqs(set_file(private, "physics-ssc"), split="pilot-private")
    later.parent.mkdir()
    _mcqs(later, split="pilot-private")
    assert split_files(private) == [private / "physics-ssc.jsonl"]
    assert "chemistry-ssc" not in check_pilot(None, paths)["sets"]
