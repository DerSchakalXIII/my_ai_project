import os
import argparse
import sys


from dotenv import load_dotenv
from google import genai
from google.genai import types
from prompts import system_prompt
from call_function import available_functions, call_function


def generate_content(client, messages, verbose=False):
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=messages,
        config=types.GenerateContentConfig(
            tools=[available_functions],
            system_instruction=system_prompt
        )
    )

    for candidate in response.candidates:
        messages.append(candidate.content)

    if not response.usage_metadata:
        raise RuntimeError("Error: No tokens were used in the prompt.")

    if verbose:
        print(f"User prompt: {messages[0].parts[0].text}")
        print(f"Prompt tokens: {response.usage_metadata.prompt_token_count}")
        print(f"Response tokens: {response.usage_metadata.candidates_token_count}")

    if response.function_calls:
        function_responses = []
        for function_call in response.function_calls:
            function_call_result = call_function(function_call, verbose=verbose)
            if not function_call_result.parts:
                raise Exception("Missing result parts")
            function_response = function_call_result.parts[0].function_response
            if function_response is None:
                raise Exception("Should be FunctionResponse object")
            if function_response.response is None:
                raise Exception("Should be actual function result")
            function_responses.append(function_call_result.parts[0])
            if verbose:
                print(f"-> {function_response.response}")
        messages.append(types.Content(role="user", parts=function_responses))

    else:
        return response.text


def main():
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("Error: Secret key not found.")
    
    parser = argparse.ArgumentParser(description="Chatbot")
    parser.add_argument("user_prompt", type=str, help="User prompt")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    messages: list[types.Content] = [
        types.Content(
            role="user",
            parts=[types.Part(text=args.user_prompt)]
        )
    ]

    client = genai.Client(api_key=api_key)

    for _ in range(20):
        result = generate_content(client, messages, verbose=args.verbose)
        if result:
            print(result)
            return
        
    print("Maximum iterations reached without a final response")
    sys.exit(1)


if __name__ == "__main__":
    main()
