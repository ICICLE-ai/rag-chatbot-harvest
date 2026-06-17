import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

MODEL_ID = "meta-llama/Llama-3.2-1B"

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.float16,
    device_map="auto"
)

async def get_model_response(user_message: str) -> str:
    messages = [
        {
            "role": "system",
            "content": "You are Extension Bot, a helpful assistant for OSU Extension agents. Your task is to help with agriculture queries."
        },
        {
            "role": "user",
            "content": user_message
        }
    ]

    prompt = f"Question: {user_message}\nAnswer: "

    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    outputs = model.generate(
        **inputs,
        max_new_tokens=256,
        temperature=0.7,
        do_sample=True
    )
    
    generated_tokens = outputs[0][inputs["input_ids"].shape[-1]:]
    answer = tokenizer.decode(generated_tokens, skip_special_tokens=True)

    return answer.strip()