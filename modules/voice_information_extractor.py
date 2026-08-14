from typing import List

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

from modules.ai_agents import BaseAgent


# ==========================================================
# Structured Output Schema
# ==========================================================

class VoiceExtractionOutput(BaseModel):

    symptoms: List[str] = Field(
        description="Symptoms currently experienced by the patient."
    )

    current_medications: List[str] = Field(
        description="Current medications the patient is taking."
    )

    previous_medications: List[str] = Field(
        description="Previous medications the patient has stopped taking."
    )

    description: str = Field(
        description="Complete description of the patient's situation in natural language."
    )


# ==========================================================
# Voice Information Extractor
# ==========================================================

class VoiceInformationExtractor(BaseAgent):

    def __init__(self):

        super().__init__()

        self.prompt = ChatPromptTemplate.from_template(
            """
You are an intelligent healthcare voice information extraction assistant.

The following text is produced by a speech recognition system after a patient
speaks naturally.

The patient may mention:

• symptoms
• current medications
• previous medications
• general condition
• medical history
• duration
• lifestyle information

Your task is ONLY to organize the information.

DO NOT diagnose.

DO NOT infer diseases.

DO NOT invent medications.

DO NOT invent symptoms.

Extract ONLY information explicitly spoken by the patient.

---------------------------------------------------------

Recognized Speech

{speech_text}

---------------------------------------------------------

Return:

1. symptoms

Examples:

Headache

Fever

Fatigue

Dizziness

Poor Sleep

---------------------------------------------------------

2. current_medications

Only medications currently being taken.

Example:

Crocin

Metformin

Vitamin D Tablets

---------------------------------------------------------

3. previous_medications

Only medications the patient clearly says they used before
or have stopped taking.

Example:

Amoxicillin

Ibuprofen

---------------------------------------------------------

4. description

Create a clean paragraph that summarizes
everything the patient said.

Keep the meaning exactly the same.

Do not add information.

Do not remove important information.

If no information exists for a field,
return an empty list or empty string.

Return structured output only.
"""
        )

        print("\nVOICE INFORMATION EXTRACTOR INITIALIZED")

        print(self.prompt.input_variables)
    def run(self, speech_text: str):

        # -----------------------------
        # Empty Speech Handling
        # -----------------------------
        if speech_text is None:
            speech_text = ""

        speech_text = speech_text.strip()

        if speech_text == "":
            return {
                "symptoms": [],
                "current_medications": [],
                "previous_medications": [],
                "description": ""
            }

        # -----------------------------
        # Structured LLM
        # -----------------------------
        structured_llm = self.llm.with_structured_output(
            VoiceExtractionOutput
        )

        chain = self.prompt | structured_llm

        print("\n" + "=" * 60)
        print("VOICE INFORMATION EXTRACTION")
        print("=" * 60)

        print("\nRecognized Speech:")
        print(speech_text)

        result = chain.invoke(
            {
                "speech_text": speech_text
            }
        )

        output = result.model_dump()

        # -----------------------------
        # Clean Symptoms
        # -----------------------------
        output["symptoms"] = [
            symptom.strip()
            for symptom in output.get("symptoms", [])
            if symptom.strip()
        ]

        # -----------------------------
        # Clean Current Medications
        # -----------------------------
        output["current_medications"] = [
            medicine.strip()
            for medicine in output.get(
                "current_medications",
                []
            )
            if medicine.strip()
        ]

        # -----------------------------
        # Clean Previous Medications
        # -----------------------------
        output["previous_medications"] = [
            medicine.strip()
            for medicine in output.get(
                "previous_medications",
                []
            )
            if medicine.strip()
        ]

        # -----------------------------
        # Clean Description
        # -----------------------------
        output["description"] = (
            output.get("description", "")
            .strip()
        )

        print("\nExtracted Information")
        print("-" * 60)

        print("\nSymptoms:")
        print(output["symptoms"])

        print("\nCurrent Medications:")
        print(output["current_medications"])

        print("\nPrevious Medications:")
        print(output["previous_medications"])

        print("\nDescription:")
        print(output["description"])

        print("=" * 60)

        return output