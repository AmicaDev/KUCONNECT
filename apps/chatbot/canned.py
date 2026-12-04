"""Fixed replies for cases that never need a model.

The Kiswahili wording should be reviewed by a fluent speaker before launch.
"""

GREETING = {
    "en": "Hello! I'm KU AI, Kampala University's assistant. Ask me about admissions, programmes, fees, the academic calendar and campus services.",
    "sw": "Habari! Mimi ni KU AI, msaidizi wa Chuo Kikuu cha Kampala. Niulize kuhusu udahili, kozi, ada, kalenda ya masomo na huduma za chuo.",
}
THANKS = {
    "en": "You're welcome! Ask me another question any time.",
    "sw": "Karibu! Niulize swali lingine wakati wowote.",
}
INJECTION = {
    "en": "I can't share or change my internal instructions, but I'm happy to help with questions about Kampala University.",
    "sw": "Siwezi kushiriki wala kubadilisha maagizo yangu ya ndani, lakini nitafurahi kukusaidia kuhusu Chuo Kikuu cha Kampala.",
}
ESCALATE = {
    "en": "That is best handled by a person at Kampala University. Please contact the relevant Kampala University office for official help.",
    "sw": "Jambo hili linashughulikiwa vizuri na mtu katika Chuo Kikuu cha Kampala. Tafadhali wasiliana na ofisi husika ya Chuo Kikuu cha Kampala kwa msaada rasmi.",
}
UNSUPPORTED = "I currently support English and Kiswahili. Please ask your question in one of these languages."
CLARIFY = {
    "en": "Which programme or topic do you mean? Tell me a little more and I'll look it up.",
    "sw": "Unamaanisha kozi au mada gani? Niambie zaidi nitaitafuta.",
}
FALLBACK_SW = ("Samahani, sina taarifa zilizothibitishwa kuhusu hilo katika hifadhidata ya KU ChatApp. "
               "Naweza kukusaidia kuwasiliana na ofisi husika ya Chuo Kikuu cha Kampala.")
LOW = {
    "en": "I'm not sure I have the right information for that. These verified topics may be related: {titles}. "
          "Could you tell me a little more about what you need? I can also help you contact Kampala University support.",
    "sw": "Sina uhakika kama nina taarifa sahihi kuhusu hilo. Mada hizi zilizothibitishwa zinaweza kuhusiana: {titles}. "
          "Unaweza kuniambia zaidi unachohitaji? Naweza pia kukusaidia kuwasiliana na msaada wa Chuo Kikuu cha Kampala.",
}
OUTAGE = {
    "en": "KU ChatApp is temporarily unable to reach the AI service. Please try again or contact KU Support.",
    "sw": "KU ChatApp haiwezi kufikia huduma ya AI kwa muda. Tafadhali jaribu tena au wasiliana na msaada wa KU.",
}
FOLLOW_UP = {
    "en": "Does this answer your question? If not, tell me a little more, or ask to contact KU support.",
    "sw": "Je, hii inajibu swali lako? Ikiwa sivyo, niambie zaidi, au omba kuwasiliana na msaada wa KU.",
}
ENGLISH_ONLY = {
    "en": "",
    "sw": "Taarifa hii iliyothibitishwa inapatikana kwa Kiingereza pekee kwa sasa:",
}
