from ai_serve_benchmark import toolread as R

NAMES = ["suchen", "ersetzen", "rechne"]


def test_gemma_call_without_its_opening_token():
    calls, rest = R.find('suchen{zeichenfolge:<|"|>Dobrinski<|"|>}', NAMES)
    assert calls == [{"name": "suchen", "arguments": {"zeichenfolge": "Dobrinski"}}]
    assert rest == ""


def test_full_gemma_call_with_values_of_every_kind():
    text = ('<|tool_call>call:ersetzen{alt:<|"|>a, b{c}<|"|>,neu:<|"|>[geschwärzt]<|"|>,n:3,x:-1.5,'
            'ja:true,nichts:null,liste:[1,<|"|>z<|"|>],tief:{k:<|"|>v<|"|>}}<tool_call|>')
    calls, _ = R.find(text, NAMES)
    assert calls == [{"name": "ersetzen", "arguments": {
        "alt": "a, b{c}", "neu": "[geschwärzt]", "n": 3, "x": -1.5, "ja": True, "nichts": None,
        "liste": [1, "z"], "tief": {"k": "v"}}}]


def test_json_body_and_quoted_keys():
    calls, _ = R.find('rechne{"ausdruck": "2*(3+4)"}', NAMES)
    assert calls == [{"name": "rechne", "arguments": {"ausdruck": "2*(3+4)"}}]


def test_several_calls_in_order_and_prose_kept():
    text = 'Ich suche erst.\nsuchen{zeichenfolge:<|"|>A<|"|>}\nersetzen{alt:<|"|>A<|"|>,neu:<|"|>B<|"|>}'
    calls, rest = R.find(text, NAMES)
    assert [c["name"] for c in calls] == ["suchen", "ersetzen"]
    assert rest == "Ich suche erst."


def test_names_not_offered_and_words_inside_others_are_not_calls():
    assert R.find('loeschen{x:1}', NAMES) == ([], 'loeschen{x:1}')
    assert R.find('vorsuchen{x:1}', NAMES)[0] == []
    assert R.find('Wir suchen {nach} etwas', NAMES)[0] == []      # a space before the brace: prose


def test_broken_body_is_left_as_text():
    text = 'suchen{zeichenfolge:<|"|>Dobrinski'
    assert R.find(text, NAMES) == ([], text)
    assert R.find('suchen{zeichenfolge}', NAMES)[0] == []


def test_as_tool_calls_gives_openai_shape():
    out = R.as_tool_calls([{"name": "suchen", "arguments": {"zeichenfolge": "ä"}}])
    assert out == [{"id": "lenient-1", "type": "function",
                    "function": {"name": "suchen", "arguments": '{"zeichenfolge": "ä"}'}}]
