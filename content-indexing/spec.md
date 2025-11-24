# Content indexing spec


This is a spec for cursor to build out the basics of a content indexer.
It has a server that can take any format of video or audio and first convert them to mp3 or mp4 using ffmpegn (which is installed on this server ).
then the files are saved to a tmp folder with uuids for names
It has a producer/consumer setup using kafka (prefer confluent libs) to handle the jobs with the message broker as a potentially shared broker within a docker-compose for this repo.
the messages consist of the file path for the file, time upload start and time upload sent, and a message id.
It uses some sort of vid recognitin/image recognition tech in the consumer to break down each of the videos and 

✅ 1. Architecture Overview (Indexer Pipeline)


Step 2 — Consumer starts index job

A Python worker pulls the job, downloads the video, and runs:

Scene boundary detection

Uniform time slicing fallback (3–5 second windows)

Object detection per clip

Action / motion recognition (optional)

Audio classification (if needed—speech/music)

Thumbnail / keyframe generation

Description summarizer (LLM optional)

Insert structured metadata into Postgres

🔧 2. Python Libraries You’ll Use (Highly Practical)
Scene Detection

Use PySceneDetect (industry standard, works with thresholds).

Detects cuts, fade-in/out, motion intensity segments.

Frame Sampling & Decoding

decord (fast, GPU-aware tensor loader)

or PyAV for FFmpeg-level control

or OpenCV if you prefer simplicity

Visual Tags / Objects

Use Ultralytics YOLOv8 for speed + simplicity.

Excellent for per-frame object detection

You will produce labels: "person", "dog", "outdoors", "car", "sports", ..."

Action Recognition (Optional)

Use PyTorchVideo (SlowFast, X3D).

Yields clip-level actions: “walking”, “talking”, “cooking”, “lifting weights”

Audio Tags (Optional)

Pydub (fast slicing)

torch.hub / VGGish / PANNs → sound events (“dog barking”, “traffic”, “applause”)

Captioning / Descriptions

Use a light LLM (like a 7B model you already run locally) only on the pre-extracted object+action tags to produce a deterministic textual description, not hallucination.

Example prompt:

Given these visual objects: [person, laptop, desk]
Given these actions: [speaking, gesturing]
Describe this clip in 1 sentence. Avoid imagination; only use the provided elements.

📇 3. What Your Postgres Schema Should Look Like

This is the core of the indexer deliverable.

postgres should be added to the new docker-compose at the root level as well alongside the kafka service, and this postgres will be accesible to other services as well

CREATE TABLE video_clips (
    clip_id UUID PRIMARY KEY,
    video_id UUID NOT NULL,
    user_id UUID NOT NULL,

    -- pointer to extracted clip file
    storage_path TEXT NOT NULL,

    -- timestamps within the original long video
    start_time_ms INT NOT NULL,
    end_time_ms INT NOT NULL,
    duration_ms INT GENERATED ALWAYS AS (end_time_ms - start_time_ms) STORED,

    -- low-level data
    objects TEXT[] DEFAULT '{}',          -- ["person", "car", "dog"]
    actions TEXT[] DEFAULT '{}',          -- ["walking", "talking"]
    scenes  TEXT[] DEFAULT '{}',          -- ["outdoor", "kitchen"]

    -- optional audio classifications
    audio_tags TEXT[] DEFAULT '{}',       -- ["music", "speech", "applause"]

    -- high-level description for LLM retrieval
    description TEXT NOT NULL,

    -- thumbnails or keyframes
    thumbnail_path TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


You will also have a videos table for original video uploads.

This schema is perfect for:

filter queries

“give me all clips with person + outdoor + walking”

semantic LLM rewriting later

Adding embeddings trivially → description_embedding VECTOR(768) if you later adopt pgvector

🔍 4. Clip-Segmentation Strategy (Industry Norms)
Option A: Scene Boundaries (best)

Use PySceneDetect’s ContentDetector to split clips along motion/brightness changes.

Typical results:

Scene lengths: 1–12 seconds

Perfect for short-form content

Option B: Fixed 3–5s windows (fallback)

If no obvious cuts are found, slice uniformly.

Combine both:

scenes = detect_scenes(video)
if empty or too coarse:
    scenes = fixed_windows(video, window=4s)

🧠 5. Clip-Level Metadata Extraction (step-by-step)
For each clip:

Extract frames (1 fps or 2 fps).

Run YOLO on each frame → collect object counts.

Compute dominant objects (top_n=3).

Run action model on short subsample.

Detect audio type (speech, music, environment...).

Use short LLM to produce 1–2 sentence deterministic description.

Generate keyframe thumbnail (mid-frame or max-entropy frame).

Store in DB.

Example Metadata Result
{
  "objects": ["person", "laptop", "desk"],
  "actions": ["speaking"],
  "audio_tags": ["speech"],
  "description": "A person sitting at a desk speaking while using a laptop."
}
