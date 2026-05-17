import os
import re
import time
import logging
import tempfile
import uuid
import threading
import datetime
from typing import Dict, Any, Optional
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydub import AudioSegment
from dotenv import load_dotenv
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

try:
    from google.cloud import storage as gcs
    from google.oauth2 import service_account as sa
    GCS_AVAILABLE = True
except ImportError:
    GCS_AVAILABLE = False

load_dotenv()  # reads .env → populates MCP_API_KEY
API_KEY = os.environ.get("MCP_API_KEY")

# --- Auth Middleware ---
class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path == "/sse":
            api_key = request.headers.get("X-API-Key")
            if not api_key:
                api_key = request.query_params.get("api_key")
                
            if not api_key or api_key != API_KEY:
                return Response("Unauthorized", status_code=401)
        return await call_next(request)

# mlx-audio imports
try:
    from mlx_audio.tts.generate import generate_audio
    MLX_AVAILABLE = True
except ImportError:
    MLX_AVAILABLE = False

# Initialize FastMCP Server
# CRITICAL: host="0.0.0.0" and enable_dns_rebinding_protection=False are required for zrok tunneling
mcp = FastMCP(
    "tts-server", 
    port=8001,
    host="0.0.0.0",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False)
)

# Store for background tasks
tasks: Dict[str, Dict[str, Any]] = {}

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tts-server")

# GCS config (optional — required for Cloud Run signed URL pattern)
GCS_BUCKET = os.environ.get("GCS_BUCKET", "podcast-uploads")
GCS_AUDIO_PREFIX = "audio"  # gs://podcast-uploads/audio/
SIGNED_URL_TTL_SECONDS = int(os.environ.get("SIGNED_URL_TTL", "3600"))  # 1 hour default

def _gcs_upload_and_sign(local_path: str, filename: str) -> Optional[str]:
    """
    Upload a local .wav file to GCS and return a V4 signed URL.
    Minimal implementation matching server_obs_mcp pattern.
    """
    if not GCS_AVAILABLE:
        return None

    try:
        client = gcs.Client()
        bucket = client.bucket(GCS_BUCKET)
        gcs_object_name = f"{GCS_AUDIO_PREFIX}/{filename}"
        blob = bucket.blob(gcs_object_name)

        blob.upload_from_filename(local_path, content_type="audio/wav")
        logger.info(f"Uploaded to gs://{GCS_BUCKET}/{gcs_object_name}")

        # Attempt standard signing (works natively in Cloud Run)
        signed_url = blob.generate_signed_url(
            version="v4",
            expiration=datetime.timedelta(seconds=SIGNED_URL_TTL_SECONDS),
            method="GET",
            service_account_email=f"podcast-agent-sa@{client.project}.iam.gserviceaccount.com"
        )
        return signed_url

    except Exception as e:
        if "private key to sign" in str(e).lower():
            logger.warning("Local user credentials detected. Using Service Account Impersonation to sign URL...")
            try:
                import google.auth
                from google.auth import impersonated_credentials
                
                creds, proj = google.auth.default()
                target_sa = f"podcast-agent-sa@{proj}.iam.gserviceaccount.com"
                
                # Create an impersonated credential
                impersonated = impersonated_credentials.Credentials(
                    source_credentials=creds,
                    target_principal=target_sa,
                    target_scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )
                
                # Re-initialize client and blob with the impersonated identity
                impersonated_client = gcs.Client(project=proj, credentials=impersonated)
                impersonated_blob = impersonated_client.bucket(GCS_BUCKET).blob(gcs_object_name)
                
                return impersonated_blob.generate_signed_url(
                    version="v4",
                    expiration=datetime.timedelta(seconds=SIGNED_URL_TTL_SECONDS),
                    method="GET"
                )
            except Exception as imp_e:
                logger.error(f"Impersonation fallback failed: {imp_e}")
                return None
        else:
            logger.error(f"GCS upload/sign failed: {e}")
            return None


def get_hardcoded_script_mock() -> str:
    """Fallback hardcoded script if none provided."""
    return """
    ---

**Podcast Title:** AI Unpacked

**Episode Title:** The Multiverse of Meaning: Understanding AI Embeddings

**Hosts:** Jamie (Knowledgeable Expert) and ALEX (Curious Wonderer)

---

**[INTRO]** (Approx. 1 min)

**(SFX: upbeat tech music, 15s, fades to background and then out)**

**ALEX:** Hello and welcome back to "AI Unpacked"! I'm Alex, your guide through the often-complex world of artificial intelligence.

**JAMIE:** And I'm Jamie, always excited to break down these fascinating topics. Great to be here, Alex!

**ALEX:** Great to have you, Jamie! So, today we're diving into something that sounds pretty fundamental to how AI understands the world: AI embeddings. Specifically, we've got a user instruction – a request, really – for us to generate a comprehensive explanation about the 'types of embeddings'. The key here is detail and complete coverage, based on a specific source material we've been looking at.

**JAMIE:** That's right, Alex. And understanding embeddings, especially the various types and the concepts our source material highlights, is absolutely crucial in today's data-driven world. Think of them as the Rosetta Stone for AI, allowing machines to find meaning in the vast, diverse data we throw at them – from text and images to even complex relationships in graphs. Without a solid grasp of embeddings, it’s hard to appreciate how AI achieves so much of what it does.

**[CORE CONCEPT EXPLAINED]** (Approx. 2 mins)

**ALEX:** The Rosetta Stone for AI – I like that! So, Jamie, let's start with the basics. This "Request for Detailed Information on Embedding Types" – what's the core idea behind embeddings themselves before we get into all the different flavors?

**JAMIE:** Absolutely. At its heart, an embedding is a way to transform diverse, often clunky, heterogeneous data – like images, chunks of text, audio clips, you name it – into a more manageable and meaningful format. Specifically, they are transformed into a **unified vector representation**. Imagine trying to directly compare a picture to a paragraph; it's apples and oranges, right?

**ALEX:** Exactly! How would a computer even begin?

**JAMIE:** Precisely. So, the **core aim of an embedding is to create a low-dimensional representation of that original data while preserving most of its essential information**. Think of it like creating a highly detailed, compact summary. And a key goal here is that objects with **similar semantic properties** – meaning, objects that are similar in meaning or concept – are positioned **closer together within what we call the embedding space**. This embedding space is essentially a multi-dimensional map where these vectors live.

**ALEX:** So, similar things are neighbors on this map? If I have an embedding for "king" and one for "queen," they'd be relatively close, but "king" and "cabbage" would be far apart?

**JAMIE:** You've got it! The result is a **compact numerical representation that retains semantic meanings**. What’s also interesting is that these embeddings can be **optimized for a specific task**. This means you could generate different embeddings for the exact same object, like a word, depending on whether you're doing sentiment analysis versus, say, topic classification. These embeddings then function as a **condensed, meaningful input for downstream applications** – think features for machine learning models, powering recommender systems, making search engines smarter, and so much more.

**ALEX:** That makes sense. So, it's not just a random conversion; it's about creating a useful, meaningful numerical fingerprint that AI can work with. And this idea of "heterogeneous data" – that just means all the different *types* of data, right?

**JAMIE:** Exactly. Text, images, audio, even structured data from tables. And that naturally leads us into the power of embeddings in **multimodality**, which is handling data from these various modalities together. A really cool example of this is using **joint embeddings**, where multiple types of objects, like text and video, are mapped into the *same* embedding space. This allows you to do things like retrieve videos based on text queries, because both the text query and the video are represented in that common vector space, designed to capture as much of the original object’s characteristics as possible.

**[DEEP DIVE: Specific Subject - Types of Embeddings Part 1: Text Embeddings - Words & Characters]** (Approx. 2 mins)

**ALEX:** Okay, so we have this general idea of embeddings as these powerful translators. The user wants a deep dive into the *types* of embeddings. Where should we start, Jamie? The source material seems to have a lot on text.

**JAMIE:** An excellent place to start, Alex, as **text embeddings** are incredibly foundational, especially in Natural Language Processing, or NLP. They are all about embedding the meaning of natural language so machines can process it for tasks like text generation, classification, and sentiment analysis. Our source material points out that these broadly fall into categories like word embeddings and document embeddings.

**ALEX:** Let's tackle **word embeddings** first. What are the key techniques there?

**JAMIE:** The source notes that some early influential techniques in this area were precursors to what we consider modern text embeddings. The most common ones mentioned are **GloVe**, **SWIVEL**, and **Word2Vec**. For instance, **Word2Vec** algorithms are quite famous. These can even be extended to the sub-word level, inspiring algorithms like **FastText**.
The source specifically highlights that Word2Vec includes two main methods: **CBOW (Continuous Bag-of-Words)** and **Skip-Gram**. It even references a diagram explaining how these work.

**ALEX:** CBOW and Skip-Gram? Can you elaborate a bit on what they do?

**JAMIE:** Sure. Think of CBOW as trying to predict a target word based on its surrounding context words – like filling in the blank in a sentence. Skip-Gram does the opposite: given a target word, it tries to predict the surrounding context words. So, one predicts the word from context, the other predicts context from the word.

**ALEX:** Interesting. So, Word2Vec sounds pretty smart. Are there any downsides?

**JAMIE:** There's a major caveat mentioned: while Word2Vec is good at capturing local statistics of words (how words co-occur within a certain sliding window), it doesn't capture the global statistics (how words relate across the entire corpus or collection of documents). This shortcoming is addressed by methods like the **GloVe** algorithm, which stands for Global Vectors for Word Representation. GloVe leverages *both* global and local statistics. It works by first creating a co-occurrence matrix, which maps out how often words appear near each other in the entire dataset. Then, GloVe uses a factorization technique on this matrix to learn the word representations. The source even mentions a 2D visualization of pre-trained GloVe and Word2Vec embeddings, which would visually show these relationships.

**ALEX:** So GloVe has a more "big picture" view than Word2Vec? And what about FastText? You mentioned it’s inspired by Word2Vec.

**JAMIE:** Exactly, GloVe gets that broader context. And **FastText** is an extension of Word2Vec that incorporates sub-word information – essentially, it breaks words down into character n-grams (sequences of characters). This is super helpful because it allows FastText to handle misspellings and words it hasn't seen before much better, and also to capture morphological similarities – like understanding that "run," "running," and "ran" are related.
The source also notes that word embeddings or sub-word embeddings can also be directly obtained from the hidden layers of language models.

**ALEX:** And what about **Character Embeddings** themselves? The source mentions them separately too.

**JAMIE:** Yes, distinct from sub-word units in FastText, **Character Embeddings** represent each individual character as a vector. This is particularly useful for handling rare or out-of-vocabulary words, as you can always break a word down into its characters. It also helps capture morphological (word structure) and syntactic (grammar) information.

**[DEEP DIVE: Required Depth - Types of Embeddings Part 2: Advanced Text & Introduction to Visual/Multimodal]** (Approx. 2.5 mins)

**ALEX:** We've covered Word2Vec, GloVe, FastText, and character embeddings. These all sound like they assign a fixed vector to a word. Are there different approaches?

**JAMIE:** That's a keen observation, Alex. What you're describing are **Non-Contextual Embeddings**, also called static embeddings. They assign a single, static vector to each word, regardless of how it's used in a sentence. The source material mentions a couple of categories here:
First, **Frequency-based Embeddings**. A classic example is **TF-IDF (Term Frequency-Inverse Document Frequency)**. This evaluates how important a word is to a document within a larger collection of documents. You can think of it as a basic embedding technique where words are represented as vectors of their TF-IDF scores.
Second, the **Prediction-based Embeddings (Static)** we just discussed, like Word2Vec, GloVe, and FastText. These learn to predict a word from its neighbors or vice-versa. Word2Vec, as we said, is efficient but has a limitation: it can't accurately distinguish contextual differences of the same word used for different meanings – like "bank" of a river versus a financial "bank."

**ALEX:** Ah, the classic "bank" problem! So, how do we solve that?

**JAMIE:** That's where **Contextual Embeddings** come in! These models are much more sophisticated because they generate *different* embeddings for the same word depending on its surrounding context in a sentence. This allows for a much more nuanced understanding. The source highlights several key ones:
    *   **ELMo (Embeddings from Language Models):** This creates word embeddings by combining outputs from all layers of a deep bidirectional LSTM (Long Short-Term Memory network), capturing both word-level features and rich contextual semantics.
    *   **BERT (Bidirectional Encoder Representations from Transformers):** This is a very powerful transformer-based model. It generates contextualized embeddings by considering both the left and right context of a word simultaneously – hence "bidirectional." BERT is pre-trained on massive datasets using tasks like Masked Language Modeling (predicting hidden words) and Next Sentence Prediction. An interesting note is that non-contextual BERT embeddings can also be extracted from its first embedding layer, which has shown promise for low-resource languages.
    *   **GPT (Generative Pre-trained Transformer):** Another well-known transformer model that can be used for word embeddings.
    *   **Transformer-XL:** This is an extension of the transformer that uses a recurrence mechanism to handle much longer contexts than standard transformers.

**ALEX:** Wow, ELMo, BERT, GPT – those are big names in AI. So, they give words different meanings based on the sentence. That makes a lot of sense. What about bigger chunks of text, like sentences or whole documents?

**JAMIE:** Absolutely. The source material covers **Sentence Embeddings** and **Document Embeddings**.
For **Sentence Embeddings**, which represent entire sentences as vectors, there are several methods:
    *   A simple approach is **Averaging Word Embeddings** within the sentence, though this can lose complex nuances.
    *   More advanced methods include the **Universal Sentence Encoder (USE)**, which uses transformer architectures.
    *   **Sentence-BERT (SBERT)** is a modification of BERT specifically designed for generating high-quality sentence embeddings.
    *   **InferSent** is another neural network-based model for this.
    *   And **Skip-Thought Vectors**, an unsupervised method that learns sentence embeddings by predicting surrounding sentences.

Then for **Document Embeddings**, representing paragraphs or entire documents:
    *   The source mentions **Shallow BoW models (Bag-of-Words)**, which are simpler, and then **Deeper pretrained large language models**, which are more sophisticated.
    *   **Doc2Vec (or Paragraph Vectors)** explicitly extends Word2Vec to learn embeddings for entire documents.
    *   And **LDA (Latent Dirichlet Allocation)**, a probabilistic model for topic modeling, can be used to create embeddings based on the distribution of topics within a document.

**ALEX:** So we can go from characters to words, sentences, and full documents! That's comprehensive for text. What about other types of data, like pictures?

**JAMIE:** Great transition! The source brings up **Image Embeddings** and **Multimodal Embeddings**. For **Image Embeddings**, these convert images into numerical vectors, often using Convolutional Neural Networks (CNNs) to extract these embeddings from the network's final layers. They capture visual similarities and are vital for tasks like image recognition, object detection, and image retrieval.

**[DEEP DIVE: Required Scope - Types of Embeddings Part 3: Beyond Text/Image, General Concepts & Broader Context]** (Approx. 3 mins)

**ALEX:** So CNNs help "see" images and turn them into vectors. What about combining different types of data, like you mentioned earlier with joint embeddings?

**JAMIE:** That's exactly what **Multimodal Embeddings** are all about, and the source gives some great detail here. They aim to unify data from different modalities – text, images, video, etc. – into a single shared vector space. The magic is that related data, regardless of its original format, will be close together in this embedding space. Data from different sources is encoded into vectors based on its meaning and stored in the same latent space. The original format becomes irrelevant once it's a vector, though metadata usually links back to the source.

**ALEX:** So, a picture of a cat and the word "cat" would end up in a similar neighborhood in this shared space?

**JAMIE:** Precisely! The source gives examples of dimensions: Google's multimodal embedding model can generate 1408-dimension vectors for combinations of image, text, and video. Azure AI Vision's image and text vectors have 1024 dimensions. Some models even let you specify lower dimensions like 128 or 512 to trade off between latency/storage and quality.
The applications are fascinating: searching images using text queries (or vice-versa), retrieving relevant graphs based on insight queries, or even searching engineering schematics based on visual similarities without needing text descriptions. Think personalized retail recommendations integrating visual, textual, and pricing data. The key idea is that the image embedding vector and the text embedding vector are in the same semantic space and have the same dimensionality, making them interchangeable for many tasks.

**ALEX:** That’s incredibly powerful! The source material also mentions **Structured Data Embeddings** and **Graph Embeddings**. What are those?

**JAMIE:** Good catch. **Structured Data Embeddings** are for data organized neatly in tables or databases. This can be general structured data, or more specifically, **user/item structured data**, which is heavily used in recommender systems to represent users and products.
And **Graph Embeddings** are really interesting because they represent not only an object but also its neighbors – its graph representation. Imagine a social network: each person is a node, and connections are edges. A graph embedding for a person would capture their semantic information *and* their relationships and associations. If two people are connected, their vectors would be similar. This can be used to predict who someone is most similar to and recommend new connections. Graph embeddings are used for node classification, link prediction, clustering, search, and more. Popular algorithms mentioned include **DeepWalk**, **Node2vec**, **LINE**, and **GraphSAGE**. The second part of our context also mentions **Graph Convolutional Networks (GCNs)** as a technique.

**ALEX:** So graph embeddings understand relationships! The source also briefly lists **Audio Embeddings**, **User Embeddings**, and **Product Embeddings**.

**JAMIE:** Yes, **Audio Embeddings** convert audio signals into vectors for tasks like speech recognition or music genre classification. **User Embeddings**, as we touched on with structured data, represent users in a system (like an e-commerce platform) to capture their preferences and behaviors for recommendations or personalized marketing. And similarly, **Product Embeddings** represent products as vectors, again often for e-commerce.

**ALEX:** This is a lot of types! The source also mentions some general categories or concepts, like **Sparse vs. Dense Embeddings** and **Contextual vs. Non-Contextual** again.

**JAMIE:** Right, these are important distinctions.
    *   **Sparse Embeddings**, like **One-Hot Encoding**, are vectors where most elements are zero. One-hot encoding is simple: each word gets a vector of zeros with a single '1' at its index in the vocabulary.
    *   **Dense Embeddings**, like those from Word2Vec or BERT, are vectors where most values are non-zero. These are usually of a user-definable size and are much better at encoding semantic meaning.
We've already discussed **Contextual vs. Non-Contextual Embeddings**: Non-contextual (like Word2Vec, GloVe) give a fixed vector per word from a lookup table, while Contextual (like ELMo, BERT) generate dynamic vectors based on the sentence, often working at a subword level.
The source also mentions **Semantic Encoding Techniques** as a more recent approach using neural networks to learn vector representations that capture semantic meaning, with Word2Vec as a popular example. And finally, **Pre-trained Embeddings**: these are embeddings trained on massive datasets that you can download and use as a starting point for your models, saving a lot of time and data.

**[REAL-WORLD IMPACT & APPLICATIONS]** (Approx. 1 min)

**ALEX:** So, Jamie, with all these different types of embeddings, what's the big picture impact? The source mentions their importance and applications.

**JAMIE:** The impact is huge. Fundamentally, embeddings **transform data** that machine learning algorithms can't directly understand (like raw text or pixels) into a numerical form they *can* process. They **capture relationships**, encoding those semantic and syntactic similarities we talked about. They also achieve **dimensionality reduction**, taking high-dimensional data and representing it in a lower-dimensional space, which reduces computational complexity and can help models generalize better. All of this leads to **improved performance** across a vast range of AI tasks.

**ALEX:** And what are some of those key applications? You’ve mentioned a few.

**JAMIE:** The list is long! The source mentions **information retrieval, search engines, machine translation, sentiment analysis, text classification, recommendation systems, image classification, topic clustering, and speech recognition.**
Crucially, the source also points out how embeddings are often combined with **Large Language Models (LLMs)** and **Vector Databases** to solve real-world problems. Vector databases are specialized systems designed for **efficient management** – storing, retrieving, and searching these vast collections of embeddings. They're key for deploying embedding-based solutions at scale, allowing for fast and scalable searching for production workloads. The source also mentions the importance of **evaluation** of embedding quality and provides **search examples**.

**[CONCLUSION & RECAP]** (Approx. 0.5 min)

**ALEX:** Wow, that's a comprehensive tour, Jamie! So, the key takeaway from our user's request for a "comprehensive explanation about 'types of embeddings'" is that there's a whole world of specialized techniques to turn almost any kind of data into meaningful numerical representations. From Word2Vec and GloVe for words, to BERT for contextual understanding, and even multimodal embeddings that bring text and images into the same meaning-space.

**JAMIE:** Exactly, Alex. We journeyed from the core concept of embeddings as semantic translators, through the diverse types like text, image, graph, and multimodal, and looked at key algorithms like Word2Vec, GloVe, BERT, and techniques like those used in graph embeddings such as Node2vec. It's all about creating these rich, low-dimensional vector spaces where meaning resides.

**[OUTRO]** (Approx. 0.5 min)

**ALEX:** A huge thank you to all our listeners for joining us on this deep dive. I certainly feel like I have a much better grasp of what embeddings are and why they're so important.

**JAMIE:** And thank you from me as well. It was a pleasure discussing this user instruction on AI **Embeddings**, drawing from the rich information in our **Source** material. Hopefully, this detailed explanation of the types and concepts helps everyone appreciate the clever ways we make data understandable to machines. Perhaps next time, we can talk more about those Vector Databases!

**ALEX:** That’s a great idea for a future episode!

**(SFX: tech music fade-in and then fades out, 10s)**

---
    """

@mcp.tool()
def synthesize_podcast_segment(script: str = "") -> Dict[str, Any]:
    """
    Kicks off a background podcast synthesis and returns a task ID.
    """
    logger.info(f"Received synthesize_podcast_segment request (script length: {len(script)})")
    if not script or script.strip() == "":
        logger.info("No script provided. Using hardcoded mock script.")
        script = get_hardcoded_script_mock()

    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "pending",
        "current_line": 0,
        "total_lines": len(script.splitlines()),
        "result_path": None,
        "gcs_signed_url": None,   # populated after GCS upload completes
        "ttl_seconds": SIGNED_URL_TTL_SECONDS,
        "error": None
    }

    # Start background synthesis
    thread = threading.Thread(target=_bg_synthesize, args=(task_id, script))
    thread.daemon = True # Ensure it doesn't block exit
    thread.start()

    return {"status": "pending", "task_id": task_id}

@mcp.tool()
def get_synthesis_status(task_id: str) -> Dict[str, Any]:
    """
    Polls the status of a long-running synthesis task.
    """
    if task_id not in tasks:
        return {"status": "not_found", "error": f"Task {task_id} not found."}
    return tasks[task_id]

def _bg_synthesize(task_id: str, script: str):
    """Internal function for background synthesis."""
    logger.info(f"Starting background synthesis for task {task_id}")
    try:
        server_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(server_dir)
        output_dir = os.path.join(project_root, "audio_io")
        os.makedirs(output_dir, exist_ok=True)
        
        output_filename = f"podcast_{task_id[:8]}.wav"
        final_output_path = os.path.join(output_dir, output_filename)
        
        full_podcast = AudioSegment.empty()
        processed_lines = 0
        lines = script.splitlines()
        tasks[task_id]["total_lines"] = len(lines)
        
        dialogue_pattern = re.compile(r"^\s*\**\s*(ALEX|JAMIE)\s*:\s*\**\s*(.+)", re.IGNORECASE)

        if not MLX_AVAILABLE:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["error"] = "MLX Audio not available."
            return

        with tempfile.TemporaryDirectory() as tmpdir:
            for i, line in enumerate(lines):
                tasks[task_id]["current_line"] = i + 1
                line = line.strip()
                if not line: continue
                
                match = dialogue_pattern.match(line)
                if not match: continue
                
                speaker = match.group(1).upper()
                dialogue = match.group(2).strip()
                cleaned_dialogue = re.sub(r'\[.*?\]|\*+', '', dialogue).strip()
                
                if not cleaned_dialogue: continue
                    
                temp_wav_path_prefix = os.path.join(tmpdir, f"line_{i}")
                tasks[task_id]["current_dialogue"] = cleaned_dialogue
                try:
                    generate_audio(
                        text=cleaned_dialogue,
                        model="mlx-community/Kokoro-82M-bf16",
                        voice="am_adam" if speaker == "ALEX" else "af_sarah",
                        file_prefix=temp_wav_path_prefix,
                        audio_format="wav",
                        sample_rate=24000,
                        join_audio=True,
                        verbose=False
                    )
                    
                    generated_file = temp_wav_path_prefix + ".wav"
                    if os.path.exists(generated_file):
                        line_audio = AudioSegment.from_wav(generated_file)
                        full_podcast += line_audio
                        full_podcast += AudioSegment.silent(duration=300)
                        processed_lines += 1
                    else:
                        logger.error(f"File not generated: {generated_file}")

                except Exception as e:
                    logger.error(f"Error synthesizing line {i}: {e}")
                    continue

            if processed_lines > 0:
                full_podcast.export(final_output_path, format="wav")

                # Upload to GCS and generate signed URL
                # This makes the audio accessible from Cloud Run without filesystem sharing
                signed_url = _gcs_upload_and_sign(
                    local_path=final_output_path,
                    filename=output_filename,
                )
                tasks[task_id]["gcs_signed_url"] = signed_url
                tasks[task_id]["result_path"] = final_output_path
                
                # CRITICAL: Set status to "completed" ONLY AFTER the upload finishes.
                # Otherwise, the client will poll "completed" and grab an empty gcs_signed_url.
                tasks[task_id]["status"] = "completed"

                if signed_url:
                    logger.info(f"Audio ready at signed URL (TTL={SIGNED_URL_TTL_SECONDS}s)")
                else:
                    logger.warning("GCS upload skipped — local path only (set GOOGLE_APPLICATION_CREDENTIALS for Cloud Run support)")
            else:
                tasks[task_id]["status"] = "error"
                tasks[task_id]["error"] = "No lines processed."

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        tasks[task_id]["status"] = "error"
        tasks[task_id]["error"] = str(e)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("TTS_PORT", "8001"))
    app = mcp.sse_app()
    app.add_middleware(APIKeyMiddleware)
    print(f"Starting TTS Server on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=True, forwarded_allow_ips="*")
