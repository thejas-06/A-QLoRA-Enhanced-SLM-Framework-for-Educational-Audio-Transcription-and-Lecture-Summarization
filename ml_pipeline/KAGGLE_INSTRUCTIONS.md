# 🚀 Step-by-Step Guide: Running QLoRA Fine-Tuning on Kaggle

This guide explains how to upload our generated dataset and notebook to **Kaggle** to train the custom SLM adapter on a free GPU in **~5 to 8 minutes**.

---

## 📁 What You Need (2 Local Files)
Use the training notebook and provide your own private training data:
1. `ml_pipeline/engineering_dataset.jsonl` (JSONL with text and summary fields; the saved run used 49 pairs)
2. `ml_pipeline/qlora_finetune.ipynb` (The complete training notebook)

---

## ⚙️ Step 1: Open Kaggle & Create a New Notebook
1. Go to [kaggle.com](https://www.kaggle.com) and log in.
2. Click **Create** (`+`) -> **New Notebook**.
3. In the top menu of the Kaggle notebook, click **File** -> **Import Notebook**.
4. Drag and drop or browse to select:
   `ml_pipeline/qlora_finetune.ipynb`

---

## ⚡ Step 2: Configure Accelerator & Internet
In the right-hand panel under **Notebook options**:
1. **Accelerator**: Select **GPU T4 x 2** (or **GPU P100**).
2. **Internet**: Toggle to **Internet On** (required to download Hugging Face model weights).

---

## 📤 Step 3: Upload the Dataset
There are two easy ways to upload `engineering_dataset.jsonl`:

**Option A (Simplest - Direct Upload):**
- In the right-hand panel under **Input**, click **Upload** -> **New Dataset**.
- Select `ml_pipeline/engineering_dataset.jsonl`.
- Give it a title like `lecture-dataset` and click **Create**.
- *(The notebook automatically auto-detects this path!)*

**Option B (File Pane):**
- In the left sidebar file browser, click the upload button and upload `engineering_dataset.jsonl` directly into `/kaggle/working/`.

---

## 🔑 Step 4: Hugging Face Authentication
The base model is `google/gemma-2-2b-it`:
1. Make sure you have clicked **Acknowledge license** on [Hugging Face Gemma 2 2B](https://huggingface.co/google/gemma-2-2b-it) (it's instant and free).
2. Get your free Hugging Face User Access Token from [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) (Read permission).
3. In Kaggle, run **Step 2** cell and paste your token when prompted (or add it as a Kaggle Secret named `HF_TOKEN`).

---

## 🚀 Step 5: Run All Cells
1. Click **Run All** (or `Shift + Enter` through the cells).
2. Training takes **~5 to 8 minutes**.
3. In **Step 8**, the notebook will generate a test summary so you can verify the model's output quality.
4. In **Step 9**, the notebook creates `custom-gemma-summarizer.zip`.

---

## 📥 Step 6: Download the Trained Adapter
1. In the right-hand panel under **Output** (`/kaggle/working`), locate `custom-gemma-summarizer.zip`.
2. Click the three dots (`...`) next to it and select **Download**.
3. Save `custom-gemma-summarizer.zip` to your project's `ml_pipeline/` folder on your laptop!

---

## 🎯 What We Do After You Download It
Once you download the zip:
1. We will extract the LoRA adapter.
2. We package it with Ollama or local HuggingFace loader.
3. We run our evaluation script to benchmark the fine-tuned model against the raw teacher model!
