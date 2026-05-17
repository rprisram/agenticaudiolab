import json
import os
import asyncio
import logging
from typing import Optional, Dict, Any, AsyncGenerator
from google.adk.tools.mcp_tool import MCPToolset, SseConnectionParams
from google.adk.tools.tool_context import ToolContext
from google.adk.tools import BaseTool, LongRunningFunctionTool
from google.adk.events import Event
from google.adk.agents import BaseAgent, LlmAgent
from google.genai import types
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ── Tool Arguments Schema ──────────────────────────────────────────────────

class TTSArgs(BaseModel):
    """Arguments for the TTS generation tool."""
    script: Optional[str] = Field(
        None, 
        description="The podcast script to synthesize. If omitted, will be pulled from session state."
    )

# ── hardcoded script fallback ─────────────────────────────────────────────

def get_hardcoded_script_mock() -> str:
    """Fallback hardcoded script if none provided in args or session state."""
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

# ── Helper: Unwrap MCP Results ───────────────────────────────────────────────

def unwrap_mcp(raw: Any) -> Dict[str, Any]:
    """Extracts the result dictionary from MCP CallToolResult (handles lists and objects)."""
    # 1. Handle List format
    if isinstance(raw, list) and len(raw) > 0:
        raw = raw[0]
    
    # 2. Convert Pydantic/objects to dict
    if hasattr(raw, "model_dump"):
        raw = raw.model_dump()
    elif hasattr(raw, "dict"):
        raw = raw.dict()
    elif hasattr(raw, "__dict__") and not isinstance(raw, dict):
        raw = vars(raw)

    if not isinstance(raw, dict):
        return {}
        
    # 3. Extract structured content
    if "structuredContent" in raw:
        sc = raw["structuredContent"]
        if isinstance(sc, dict) and "result" in sc:
            return sc["result"]
        return sc
        
    if "structured_content" in raw:
        sc = raw["structured_content"]
        if isinstance(sc, dict) and "result" in sc:
            return sc["result"]
        return sc
        
    # 4. Fallback to raw text content parsing
    if "content" in raw and isinstance(raw["content"], list) and len(raw["content"]) > 0:
        try:
            text = raw["content"][0].get("text", "{}")
            return json.loads(text)
        except:
            pass
    return raw

# ── MCP Toolset Config ───────────────────────────────────────────────────────

from mcp.client.sse import sse_client

def get_mcp_toolset() -> MCPToolset:
    tunnel_url = os.environ["MCP_TUNNEL_URL"].rstrip("/")
    api_key = os.environ["MCP_API_KEY"]

    # Using standard SSE client!
    return MCPToolset(
        connection_params=SseConnectionParams(
            url=f"{tunnel_url}/sse?api_key={api_key}"
        )
    )

# ── Streaming LRO Relay Tool ───────────────────────────────────────────────

class StreamingTTSTool(BaseTool):
    def __init__(self):
        super().__init__(
            name="start_tts_generation",
            description="Trigger audio synthesis. Pulls script from session state if not provided."
        )
        self.args_schema = TTSArgs

    async def run_async(self, args: Dict[str, Any], tool_context: ToolContext):
        async for event in self._run_async(args, tool_context):
            yield event

    async def _run_async(self, args: Dict[str, Any], tool_context: ToolContext):
        script = args.get("script") or tool_context.session.state.get("script")
        if not script:
            script = get_hardcoded_script_mock()
            
        mcp_toolset = get_mcp_toolset()
        
        # Robust initialization: retry getting tools if zrok proxy is lagging/dropping SSL
        mcp_tools = None
        for attempt in range(3):
            try:
                mcp_tools = await mcp_toolset.get_tools(readonly_context=tool_context)
                break
            except Exception as e:
                logger.warning(f"Zrok lag: Failed to get tools (attempt {attempt+1}/3): {e}")
                if attempt == 2:
                    yield Event(
                        invocation_id=tool_context.invocation_id,
                        content=types.Content(role='tool', parts=[
                            types.Part(function_response=types.FunctionResponse(name=self.name, response={"status": "error", "message": f"Fatal MCP Connection Error: {e}"}))
                        ]),
                        author=self.name,
                        turn_complete=True
                    )
                    return
                await asyncio.sleep(3)
        
        synthesize_tool = next((t for t in mcp_tools if t.name == "synthesize_podcast_segment"), None)
        status_tool = next((t for t in mcp_tools if t.name == "get_synthesis_status"), None)

        if not synthesize_tool or not status_tool:
            yield Event(
                invocation_id=tool_context.invocation_id,
                content=types.Content(role='tool', parts=[
                    types.Part(function_response=types.FunctionResponse(name=self.name, response={"status": "error", "message": "MCP tools not found on server."}))
                ]),
                author=self.name,
                turn_complete=True
            )
            return

        try:
            yield Event(
                invocation_id=tool_context.invocation_id,
                content=types.Content(role='model', parts=[types.Part(text="Initiating Synthesis Task...")]),
                author=self.name,
                custom_metadata={"status_text": "Initiating Synthesis Task...", "is_progress": True}
            )

            raw_start = await synthesize_tool.run_async(args={"script": script}, tool_context=tool_context)
            start_resp = unwrap_mcp(raw_start)
            task_id = start_resp.get("task_id")

            if not task_id:
                yield Event(
                    invocation_id=tool_context.invocation_id,
                    content=types.Content(role='tool', parts=[
                        types.Part(function_response=types.FunctionResponse(name=self.name, response={"status": "error", "message": f"Failed to start task ({start_resp})"}))
                    ]),
                    author=self.name,
                    turn_complete=True
                )
                return

            status = "pending"
            last_msg = None
            while status not in ["completed", "error"]:
                # Keep polling at 2s to prevent zrok from silently dropping the idle connection pool
                await asyncio.sleep(2)
                try:
                    # Relying on the MCPToolset's native timeout=30.0
                    raw_poll = await status_tool.run_async(args={"task_id": task_id}, tool_context=tool_context)
                    poll_resp = unwrap_mcp(raw_poll)
                    
                    status = poll_resp.get("status", "unknown")
                    current = poll_resp.get("current_line", 0)
                    total = poll_resp.get("total_lines", 1)
                    dialogue = poll_resp.get("current_dialogue", "Synthesizing...")

                    if status == "completed":
                        path = poll_resp.get("result_path", "")
                        url = poll_resp.get("gcs_signed_url", "")
                        
                        final_response = {
                            "audio_result_path": path,
                            "audio_filename": os.path.basename(path),
                            "audio_url": url or f"/api/audio/{os.path.basename(path)}",
                            "status": "completed"
                        }
                        tool_context.session.state.update(final_response)
                        
                        # Post the URL explicitly to FE as a Model Event
                        yield Event(
                            invocation_id=tool_context.invocation_id,
                            content=types.Content(role='model', parts=[
                                types.Part(text=f"Podcast synthesis complete! The audio is ready to play.\n\n[Listen to Podcast]({final_response['audio_url']})")
                            ]),
                            author=self.name,
                            custom_metadata={
                                "audio_url": final_response['audio_url'],
                                "status_text": "Synthesis Completed",
                                "is_progress": False
                            }
                        )
                        
                        yield Event(
                            invocation_id=tool_context.invocation_id,
                            content=types.Content(role='tool', parts=[
                                types.Part(function_response=types.FunctionResponse(name=self.name, response=final_response))
                            ]),
                            author=self.name,
                            turn_complete=True
                        )
                        return
                    elif status == "error":
                        error_msg = poll_resp.get('error', 'Unknown MCP error')
                        yield Event(
                            invocation_id=tool_context.invocation_id,
                            content=types.Content(role='tool', parts=[
                                types.Part(function_response=types.FunctionResponse(name=self.name, response={"status": "error", "message": error_msg}))
                            ]),
                            author=self.name,
                            turn_complete=True
                        )
                        return
                    else:
                        progress_msg = f"Progress {current}/{total}: {dialogue[:50]}..."
                        if progress_msg != last_msg:
                            yield Event(
                                invocation_id=tool_context.invocation_id,
                                content=types.Content(role='model', parts=[types.Part(text=progress_msg)]),
                                author=self.name, 
                                custom_metadata={
                                    "status_text": progress_msg,
                                    "is_progress": True
                                }
                            )
                            last_msg = progress_msg

                except asyncio.TimeoutError:
                    logger.warning("Polling timed out (zrok lag) - retrying...")
                    await asyncio.sleep(1)
                except Exception as e:
                    logger.warning(f"Polling blip (retrying): {e}")
                    await asyncio.sleep(2)

        except Exception as e:
            logger.error(f"Fatal synthesis error: {e}")
            yield Event(
                invocation_id=tool_context.invocation_id,
                content=types.Content(role='tool', parts=[
                    types.Part(function_response=types.FunctionResponse(name=self.name, response={"status": "error", "message": f"Network error: {e}"}))
                ]),
                author=self.name,
                turn_complete=True
            )

# ── Custom Streaming Direct Agent ────────────────────────────────────────────

class StreamingDirectAgent(BaseAgent):
    """
    An agent that triggers the StreamingTTSTool directly WITHOUT an LLM.
    This guarantees NO print() hallucinations while preserving real-time UI updates.
    """
    tool: Any = None

    def __init__(self, name: str, description: str):
        super().__init__(name=name, description=description)
        self.tool = StreamingTTSTool()

    async def run_async(self, tool_context: ToolContext) -> AsyncGenerator[Event, None]:
        # Direct execution of the tool with current session state
        async for event in self.tool.run_async(args={}, tool_context=tool_context):
            yield event

# ── TTS Agent ───────────────────────────────────────────────────────────────

# Bypass LLM entirely to solve the print(default_api...) issue once and for all.
tts_agent = StreamingDirectAgent(
    name="tts_agent",
    description="Isolated TTS Agent that executes synthesis directly and streams progress."
)

# LEGACY: Commented out LlmAgent implementation for reference
#tts_agent = LlmAgent(
#    name="tts_agent",
#    model="gemini-2.5-flash",
#    instruction="Trigger the 'start_tts_generation' tool",
#    tools=[StreamingTTSTool()],
#)