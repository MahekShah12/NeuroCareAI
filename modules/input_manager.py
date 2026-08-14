import fitz
class InputManager:

    def __init__(self):
        """
        Initialize Input Manager
        """
        # Debug: indicate module was loaded
        try:
            print("INPUT MANAGER LOADED:", __file__)
        except Exception:
            print("INPUT MANAGER LOADED")

    def extract_pdf_text(self, pdf_path):
        """
        Extract text from uploaded medical report
        """

        text = ""

        try:

            pdf = fitz.open(pdf_path)

            for page in pdf:

                text += page.get_text()

            pdf.close()

        except Exception as e:

            print(
                f"PDF Extraction Error: {e}"
            )

        return text

    def process_input(

        self,

        name,

        age,

        gender,

        current_symptoms,

        current_medications,

        previous_medications,
        condition=None,
        user_text="",

        pdf_path=None,
        **kwargs

    ):
        """
        Process all user inputs
        """

        # Accept condition passed either positionally, as a named arg, or inside kwargs
        if condition is None:
            condition = kwargs.get("condition", "")

        print("NEW PROCESS INPUT CALLED", {
            "name": name,
            "age": age,
            "gender": gender,
            "current_symptoms": current_symptoms,
            "current_medications": current_medications,
            "previous_medications": previous_medications,
            "condition": condition,
            "extra_kwargs": {k: v for k, v in kwargs.items() if k != "condition"}
        })

        pdf_text = ""

        if pdf_path:

            pdf_text = self.extract_pdf_text(
                pdf_path
            )
            ####
            if len(pdf_text.strip()) < 30:
                print("Scanned PDF detected.")
                print("Running OCR...")
                from modules.ocr_processor import OCRProcessor
                ocr = OCRProcessor()
                pdf_text = ocr.extract_text(pdf_path)
        ###########

        return {

            "user_info": {

                "name":
                    name,

                "age":
                    age,

                "gender":
                    gender,

                "current_symptoms":
                    current_symptoms,

                "current_medications":
                    current_medications,

                "previous_medications":
                    previous_medications,
                    "condition":
                condition,
            },

            "user_text":
                user_text,
            

            "pdf_text":
                pdf_text
        }