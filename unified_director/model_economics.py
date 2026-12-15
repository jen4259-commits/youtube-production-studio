"""Published rate snapshot; estimates only, not provider quota confirmation."""
RATES = {
    "@cf/meta/llama-3.1-8b-instruct": (25608,75147),
    "@cf/meta/llama-3.1-8b-instruct-fp8-fast": (4119,34868),
    "@cf/ibm-granite/granite-4.0-h-micro": (1542,10158),
    "@cf/qwen/qwen3-30b-a3b-fp8": (4625,30475),
}
SOURCE = "https://developers.cloudflare.com/workers-ai/platform/pricing/"
def estimate(model, input_tokens, output_tokens):
    if any(type(n) is not int or n<0 for n in (input_tokens,output_tokens)):
        raise ValueError("Invalid token counts")
    a,b=RATES[model]
    return (a*input_tokens+b*output_tokens+999)//1000

def select(task_class, qualified, input_tokens, output_tokens):
    candidates=[m for m in RATES if qualified.get((task_class,m)) is True]
    if not candidates:
        raise PermissionError("No qualified model for assignment")
    return min(candidates,key=lambda m:(estimate(m,input_tokens,output_tokens),m))
