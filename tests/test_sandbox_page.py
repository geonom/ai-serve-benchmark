"""A whole page written by a model, opened to be used like a person would (sandbox.Sandbox.page). The rules:
the page reaches nothing outside itself, cannot hold the run up, and what it hands over arrives as plain data."""
import pytest

from ai_serve_benchmark import sandbox

pytestmark = pytest.mark.skipif(bool(sandbox.available()), reason=sandbox.available() or "")


@pytest.fixture(scope="module")
def box():
    with sandbox.Sandbox() as b:
        yield b


def test_the_page_runs_and_what_it_sends_arrives_as_data(box):
    html = ("<button onclick=\"kernweissSenden({kunde:'K-1', n:[1,2]})\">Los</button>")
    with box.page(html) as (page, sent):
        page.get_by_role("button", name="Los").click()
        page.wait_for_timeout(50)
        assert sent == [{"kunde": "K-1", "n": [1, 2]}]


def test_no_network_no_other_page_no_popup(box):
    html = ("<p id=o>?</p><img src='http://127.0.0.1:8030/favicon.ico' onload=\"o.textContent+='img'\">"
            "<script>fetch('http://127.0.0.1:8030/api/version').then(()=>o.textContent+='net')"
            ".catch(()=>o.textContent+='blocked'); const w = window.open('http://127.0.0.1:8030/');"
            "o.textContent += w ? 'popup' : 'nopopup';</script>")
    with box.page(html) as (page, sent):
        page.wait_for_timeout(300)
        text = page.locator("#o").inner_text()
        assert "blocked" in text and "net" not in text and "img" not in text
        others = [p for p in page.context.pages if p not in (page, box._page)]
        assert others == []                                 # a popup, if one opened, is closed again
    with box.page("<script>location.href='http://127.0.0.1:8030/'</script><p>x</p>") as (page, sent):
        page.wait_for_timeout(200)
        assert "version" not in page.content()             # whatever the page shows now, it is not the server's


def test_an_endless_loop_fails_that_page_and_the_next_one_works(box):
    with pytest.raises(sandbox.PageError):
        with box.page("<script>for(;;){}</script>") as (page, sent):
            page.locator("body").inner_text()
    with box.page("<p>da</p>") as (page, sent):
        assert page.locator("p").inner_text() == "da"


def test_a_page_that_hangs_later_fails_the_step_not_the_run(box):
    with pytest.raises(sandbox.PageError):
        with box.page("<button onclick='for(;;){}'>x</button>") as (page, sent):
            page.get_by_role("button").click()
            page.locator("body").inner_text()
    with box.page("<p>da</p>") as (page, sent):
        assert page.locator("p").inner_text() == "da"


def test_dialogs_do_not_hold_the_run_up(box):
    with box.page("<button onclick=\"alert('a'); confirm('b'); kernweissSenden(1)\">x</button>") as (page, sent):
        page.get_by_role("button").click()
        page.wait_for_timeout(100)
        assert sent == [1]


def test_an_overlong_page_is_refused_unopened(box):
    with pytest.raises(sandbox.PageError):
        with box.page("<p>" + "x" * (sandbox.MAX_PAGE + 1)) as (page, sent):
            pass
    with pytest.raises(sandbox.PageError):
        with box.page(None) as (page, sent):
            pass


def test_only_bounded_plain_data_comes_back(box):
    html = ("<script>kernweissSenden('x'.repeat(5000000)); for (let i = 0; i < 500; i++) kernweissSenden(i);"
            "kernweissSenden(document.body);</script>")
    with box.page(html) as (page, sent):
        page.wait_for_timeout(300)
        assert len(sent) <= sandbox.MAX_SENT
        assert all(len(repr(s)) <= sandbox.MAX_SENT_CHARS + 50 for s in sent)


def test_nothing_carries_over_from_one_page_to_the_next(box):
    with box.page("<script>window.name='left'; try{localStorage.setItem('a','1')}catch(e){}</script>") as (p, s):
        pass
    with box.page("<p id=o></p><script>let v=''; try{v=localStorage.getItem('a')}catch(e){}"
                  "o.textContent = '[' + window.name + '|' + v + ']'</script>") as (page, sent):
        assert page.locator("#o").inner_text() in ("[|]", "[|null]")


def test_a_page_that_kills_the_renderer_fails_and_the_next_one_works(box):
    hog = "<script>const a=[]; for(;;){ a.push(new Array(1e6).fill(1.5)); }</script>"
    with pytest.raises(sandbox.PageError):
        with box.page(hog) as (page, sent):
            page.locator("body").inner_text()
    with box.page("<p>da</p>") as (page, sent):
        assert page.locator("p").inner_text() == "da"


def test_an_error_without_text_still_gives_a_page_error_line():
    """2026-12-14: an empty message ended a run with IndexError instead of failing that one page."""
    assert sandbox.first_line(RuntimeError("")) == "RuntimeError"
    assert sandbox.first_line(RuntimeError("\n")) == "RuntimeError"
    assert sandbox.first_line(TimeoutError("Timeout 3000ms\ncall log")) == "Timeout 3000ms"
    assert len(sandbox.first_line(ValueError("x" * 1000), sandbox.MAX_ERROR)) == sandbox.MAX_ERROR
