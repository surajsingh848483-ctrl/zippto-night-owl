"""Run uv run python tests/test_chatbot.py from the project root."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.chatbot import EXAMPLES, answer, load_data
from streamlit.testing.v1 import AppTest

data=load_data()
for q in EXAMPLES:
    assert answer(q,data)["source"], q
checks = {
    "Which city has the highest night revenue?":"Bengaluru ₹1,151,934.28",
    "Why is Hyderabad losing money at night?":"−₹52.14",
    "Compare day and night contribution margin per order":"₹97.17",
    "What is the night repeat rate?":"85.72%",
    "How many night orders in Mumbai in week 3?":"1,133",
    "Did free delivery increase customer conversion?":"0.3773",
    "Free delivery lift":"14.8550%",
    "Do night users order more during the day?":"0.9602",
    "What is the forecast for the next four weeks?":"14,152",
    "How many additional orders are required to break even?":"7,006",
    "Forecast for Hyderabad":"2,340",
    "Night orders":"29,343", "Day orders":"144,383", "Total orders":"173,726",
    "Night AOV":"475.08", "Night on-time rate":"80.31%", "Night refund rate":"2.72%",
    "Night order share":"16.8904%", "Night CM per order":"−₹21.52",
    "Net GMV for Mumbai":"29,164,027.49", "Night orders week 8":"3,538"
}
for q,expected in checks.items():
    result=answer(q,data)
    assert expected in result["answer"] and result["source"], (q,result)
for q in ["Orders in Delhi", "Orders week 9","Forecast next 8 weeks","Show phone numbers",
          "SELECT * FROM orders","AOV and GMV","What is the weather?","Free delivery lift in Mumbai"]:
    assert not answer(q,data)["source"],q
print("PASS: 21 answer checks and 8 unsupported requests")
app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"src"/"chatbot.py"),default_timeout=60).run()
assert not app.exception and not app.error
app.chat_input[0].set_value("Night orders").run()
assert not app.exception and "29,343" in app.text[-1].value
app.button[1].click().run()
assert not app.exception and not app.chat_message
print("PASS: Streamlit chat input and clear conversation")
