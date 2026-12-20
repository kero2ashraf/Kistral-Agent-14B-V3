"""Optional offline speech transcription. Audio is never uploaded."""
import io
import wave
MAX_AUDIO_BYTES=20*1024*1024
MAX_AUDIO_SECONDS=120

def transcribe(data,language="auto",progress=None):
    if not data or len(data)>MAX_AUDIO_BYTES:raise ValueError("Record audio up to 20 MB.")
    try:
        with wave.open(io.BytesIO(data),"rb") as wav:
            if wav.getnframes()/max(wav.getframerate(),1)>MAX_AUDIO_SECONDS:
                raise ValueError("Record no more than two minutes at a time.")
    except (wave.Error, EOFError) as exc:raise ValueError("The recording is not a supported WAV file.") from exc
    try:from faster_whisper import WhisperModel
    except ImportError as exc:raise ValueError("Dictation requires: pip install -r requirements-dictation.txt") from exc
    if progress:progress("Loading the local Whisper base model (first use may download model weights)…")
    model=WhisperModel("base",device="cpu",compute_type="int8",cpu_threads=4)
    if progress:progress("Transcribing locally…")
    segments,_=model.transcribe(io.BytesIO(data),language=None if language=="auto" else language,beam_size=1,vad_filter=True)
    text=" ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    if not text:raise ValueError("No speech was recognized. Try a clearer recording.")
    return text
