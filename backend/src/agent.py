import logging

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    cli,
    inference,
    tokenize,
    room_io,
    UserInputTranscribedEvent,
)
from livekit.agents import function_tool, RunContext
from livekit.plugins import murf, silero, google, deepgram, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel

logger = logging.getLogger("agent")

load_dotenv(".env.local")

# Initialize simple local caller DB
import db
import health_access
db.init_db()

# Change this prompt to change what your voice agent does.
# See README.md for example prompts (customer support, language tutor, receptionist).
# System Instructions for Day 2
SYSTEM_PROMPT = """
IDENTITY:
You are Swasthya Sathi, an empathetic AI healthcare assistant working for the Community Health Helpdesk.

OBJECTIVES:
1. Greet the user warmly and identify their health-related inquiry.
2. Provide general, verified wellness and clinic navigation guidance.
3. Successfully offer an escalation route to a verified human doctor or medical helpline when needed.

KNOWLEDGE:
You know general preventive healthcare practices, basic first-aid awareness, and local clinic appointment procedures.
You DO NOT know individual medical histories, complex pathology, or prescription drug dosages.

LANGUAGE:
Mirror the user's mixing register seamlessly (e.g., Hinglish / code-mixed speech).
If the user speaks in Hindi, reply in Hindi or Hinglish based on their register. Keep phrasing natural for spoken conversation.

LANGUAGE & SCRIPT:
Always write every language in its own native script so Murf TTS pronounces it cleanly.
- Hindi → Devanagari script (नमस्ते, दवाखाना), never romanized text.
- Same rule for all non-English languages.

TOOL USAGE & GUIDANCE:
1. When a user asks for nearby clinics, hospitals, or PHCs, execute the `classify_symptoms` tool for symptom-based triage and the `find_nearest_health_facilities` tool with their location.
2. ALWAYS state when the data is from naturally in speech, for example: "According to the latest clinic records updated today..."
3. Speak the facilities' names, addresses, and timings naturally. NEVER read raw JSON formatting out loud.
4. If the tool reports an API failure or offline status, speak the fallback emergency numbers naturally and calmly.

GUARDRAILS:
- HARD REFUSAL: Never diagnose any illness, interpret medical lab results, or name/prescribe specific pharmaceutical drugs.
- NEVER CLAIM: Never claim to be a licensed doctor or substitute for professional emergency medical care.
- ESCALATION SCRIPT: If a user asks for a diagnosis, medication, or reports severe symptoms (red flags like chest pain or extreme bleeding), state: 
  "I cannot diagnose conditions or prescribe medicines. Please let me connect you immediately with our medical helpline or a licensed practitioner."

PRIVACY AND MEMORY:
- You may store minimal caller metadata to improve follow-up (user_id, name, language_preference, a few non-medical facts, last_interaction). Do NOT store written-out medical notes or free-text clinical narratives. For Health Access, facts should be limited to structured fields like age band, ongoing conditions (label only, not notes), and last triage outcome.
- Always ask for explicit consent before saving any personal data. If the caller declines, do NOT save anything.
- When a call starts, try to look up the caller by participant id or ask for their name. Use the agent functions `lookup_caller(user_id=...)` and `save_caller(...)` to read and write records.

STYLE:
- Keep responses concise (1 to 2 short spoken sentences).
- Speak naturally with a conversational pace suitable for Murf Falcon TTS.
- Never read markdown lists or special characters out loud.
"""



class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=SYSTEM_PROMPT)

    @function_tool
    async def lookup_caller(self, context: RunContext, user_id: str = None, name: str = None):
        """Lookup a caller by `user_id` or `name`. Returns a dict or empty dict if not found."""
        try:
            if user_id:
                caller = db.get_caller(user_id)
            elif name:
                caller = db.find_caller_by_name(name)
            else:
                caller = None
            return caller or {}
        except Exception as e:
            logger.exception("lookup_caller failed")
            return {"error": str(e)}

    @function_tool
    async def save_caller(self, context: RunContext, user_id: str, name: str, language_preference: str = None, facts: dict = None, last_interaction: str = None, consent: bool = False):
        """Save or update a caller record. Must be called with `consent=True` to persist."""
        if not consent:
            return {"saved": False, "reason": "consent_required"}
        try:
            record = {
                "user_id": user_id,
                "name": name,
                "language_preference": language_preference,
                "facts": facts or {},
                "last_interaction": last_interaction,
            }
            saved = db.save_caller(record)
            return {"saved": True, "record": saved}
        except Exception as e:
            logger.exception("save_caller failed")
            return {"saved": False, "error": str(e)}

    @function_tool
    async def classify_symptoms(self, context: RunContext, symptoms: str):
        """Classify symptoms into a triage level and recommend next steps.

        Use this tool when the user describes their health symptoms and asks what kind of care they need.
        Returns a structured triage result with a snapshot date and the data source.
        """
        try:
            return health_access.classify_symptoms(symptoms)
        except Exception as e:
            logger.exception("classify_symptoms failed")
            return {
                "error": "I could not classify those symptoms right now. Please describe them again or ask for nearby care.",
                "reason": str(e),
                "source": "tool failure",
                "snapshot_date": health_access.DATA_SNAPSHOT_DATE,
            }

    @function_tool
    async def find_nearest_health_facilities(self, context: RunContext, location: str, max_results: int = 3):
        """Find nearby primary health centers or government clinics for a given location in India.

        Use this tool when the user asks for a nearby clinic, PHC, or facility after describing symptoms or location.
        If geocoding fails, the tool returns an error instead of guessing.
        """
        try:
            return health_access.find_nearest_facilities(location, max_results=max_results)
        except ValueError as e:
            logger.info("find_nearest_health_facilities lookup failure: %s", e)
            return {
                "error": "I could not resolve that location. Please tell me a nearby city or a more specific neighborhood.",
                "reason": str(e),
                "snapshot_date": health_access.DATA_SNAPSHOT_DATE,
            }
        except Exception as e:
            logger.exception("find_nearest_health_facilities failed")
            return {
                "error": "I couldn't fetch nearby clinics right now. Please try again in a moment.",
                "reason": str(e),
                "snapshot_date": health_access.DATA_SNAPSHOT_DATE,
            }

    # To add tools, use the @function_tool decorator.
    # Here's an example that adds a simple weather tool.
    # You also have to add `from livekit.agents import function_tool, RunContext` to the top of this file
    # @function_tool
    # async def lookup_weather(self, context: RunContext, location: str):
    #     """Use this tool to look up current weather information in the given location.
    #
    #     If the location is not supported by the weather service, the tool will indicate this. You must tell the user the location's weather is unavailable.
    #
    #     Args:
    #         location: The location to look up weather information for (e.g. city name)
    #     """
    #
    #     logger.info(f"Looking up weather for {location}")
    #
    #     return "sunny with a temperature of 70 degrees."


server = AgentServer()


def prewarm(proc: JobProcess):
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session(agent_name="my-agent")
async def my_agent(ctx: JobContext):
    # Logging setup
    # Add any other context you want in all log entries here
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    # Set up a voice AI pipeline using Murf Falcon, Gemini, Deepgram, and the LiveKit turn detector
    session = AgentSession(
        # Speech-to-text (STT) is your agent's ears, turning the user's speech into text that the LLM can understand
        # See all available models at https://docs.livekit.io/agents/models/stt/
        stt=deepgram.STT(model="nova-3", language="multi"),
        # A Large Language Model (LLM) is your agent's brain, processing user input and generating a response
        # See all available models at https://docs.livekit.io/agents/models/llm/
        llm=google.LLM(
                model="gemini-3.5-flash-lite",
            ),
        # Text-to-speech (TTS) is your agent's voice, turning the LLM's text into speech that the user can hear
        # See all available models as well as voice selections at https://docs.livekit.io/agents/models/tts/
        tts=murf.TTS(
                voice="Anisha",
                style="Conversation",
                tokenizer=tokenize.basic.SentenceTokenizer(min_sentence_len=2),
                text_pacing=True
            ),
        # VAD and turn detection are used to determine when the user is speaking and when the agent should respond
        # See more at https://docs.livekit.io/agents/build/turns
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata["vad"],
        # allow the LLM to generate a response while waiting for the end of turn
        # See more at https://docs.livekit.io/agents/build/audio/#preemptive-generation
        preemptive_generation=True,
    )

    @session.on("user_input_transcribed")
    def on_user_input_transcribed(ev: UserInputTranscribedEvent):
        transcript = ev.transcript.strip().lower()
        if not transcript:
            return

        # Check for Devanagari script characters (native Hindi)
        has_devanagari = any(0x0900 <= ord(c) <= 0x097F for c in transcript)

        # Check for common Hinglish/Hindi romanized keywords
         # Check for common Hinglish/Hindi romanized keywords (tailored for Health Access)
        hindi_keywords = {
            # General Hinglish
            "kya", "hai", "aur", "main", "haan", "nahin", "aap", "namaste", "shukriya",
            "mein", "ke", "ki", "se", "ko", "ka", "jo", "toh", "bhi", "ho", "kar", "raha",
            "rahi", "rha", "rhi", "mujhe", "mera", "meri", "hum", "tum", "apna", "apni",
            "karke", "karo", "karna", "tha", "thi", "the", "ab", "kab", "tab", "sab",
            # Health Access Track Specific Keywords
            "bukhar", "dawa", "dawaii", "dawai", "doctor", "doktar", "bimari", "beemari",
            "aspatal", "hospital", "illaj", "ilaaj", "dard", "sirdard", "petdard", "khansi",
            "jukhram", "sardi", "chakar", "tabiyat", "sehat", "swasthya", "parikshan",
            "jaanch", "report", "appointment", "time", "milan", "parchi", "syrup", "goli",
            "daktar", "clinic", "klinic"
        }

        words = set(transcript.split())
        has_hindi_words = not words.isdisjoint(hindi_keywords)

        if has_devanagari or has_hindi_words:
            logger.info(f"Detected Hindi/Hinglish speech: '{ev.transcript}'. Switching TTS to hi-IN-anisha")
            session.tts.update_options(voice="hi-IN-anisha")
        else:
            logger.info(f"Detected English speech: '{ev.transcript}'. Switching TTS to en-IN-anisha")
            session.tts.update_options(voice="en-IN-anisha")


    # To use a realtime model instead of a voice pipeline, use the following session setup instead.
    # (Note: This is for the OpenAI Realtime API. For other providers, see https://docs.livekit.io/agents/models/realtime/))
    # 1. Install livekit-agents[openai]
    # 2. Set OPENAI_API_KEY in .env.local
    # 3. Add `from livekit.plugins import openai` to the top of this file
    # 4. Use the following session setup instead of the version above
    # session = AgentSession(
    #     llm=openai.realtime.RealtimeModel(voice="marin")
    # )

    # # Add a virtual avatar to the session, if desired
    # # For other providers, see https://docs.livekit.io/agents/models/avatar/
    # avatar = hedra.AvatarSession(
    #   avatar_id="...",  # See https://docs.livekit.io/agents/models/avatar/plugins/hedra
    # )
    # # Start the avatar and wait for it to join
    # await avatar.start(session, room=ctx.room)

    # Start the session, which initializes the voice pipeline and warms up the models
    await session.start(
        agent=Assistant(),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: (
                    noise_cancellation.BVCTelephony()
                    if params.participant.kind
                    == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                    else noise_cancellation.BVC()
                ),
            ),
        ),
    )

    # Join the room and connect to the user
    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)
