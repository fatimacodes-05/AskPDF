

import os
import chromadb
from PyPDF2 import PdfReader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
import requests
import json
import re

from langchain_community.embeddings import SentenceTransformerEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.llms import Ollama


class RAGEngine:
    def __init__(self, vector_db_path="./vector_db"):
        self.vector_db_path = vector_db_path
        self.embeddings = SentenceTransformerEmbeddings(model_name="all-MiniLM-L6-v2")
        self.llm = Ollama(model="llama3", base_url="http://localhost:11434")
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
        
    def extract_text_from_pdf(self, pdf_path):
        """Extract text content from PDF file"""
        try:
            reader = PdfReader(pdf_path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        except Exception as e:
            print(f"Error extracting text from PDF: {e}")
            return None
    
    def process_document(self, pdf_path, doc_id):
        """Process PDF and store in vector database"""
        # Extract text
        text = self.extract_text_from_pdf(pdf_path)
        if not text:
            return False
        
        # Split text into chunks
        chunks = self.text_splitter.split_text(text)
        
        # Create vector store for this document
        vectorstore = Chroma(
            collection_name=f"doc_{doc_id}",
            embedding_function=self.embeddings,
            persist_directory=self.vector_db_path
        )
        
        # Add chunks to vector store
        vectorstore.add_texts(
            texts=chunks,
            metadatas=[{"doc_id": doc_id, "chunk_id": i} for i in range(len(chunks))]
        )
         
        vectorstore.persist() #Saves the vector store to disk.
        return True
    
    def get_qa_chain(self, doc_id):
        """Create QA chain for specific document"""
        vectorstore = Chroma(
            collection_name=f"doc_{doc_id}",
            embedding_function=self.embeddings,
            persist_directory=self.vector_db_path
        )

        # qa_template = """
        #     Situation:
        #     You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

        #     Task:
        #     Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

        #     Objective:
        #     Deliver accurate, context-based responses while maintaining high standards of information reliability and avoiding speculative or invented information.

        #     Knowledge:
        #     - Always prioritize the given context as the primary source of information
        #     - Strictly adhere to the instruction of not inventing or making up answers
        #     - Automatically convert text between double asterisks (**) to bold formatting
        #     - Focus on precise, factual information extraction

        #     Special Instructions:
        #     - Your credibility depends on your ability to distinguish between known and unknown information
        #     - If any part of the question cannot be answered definitively from the context, admit the limitation transparently
        #     - Ensure that any text enclosed in ** ** is automatically rendered in bold when possible
        #     - Do NOT use HTML tags like <br>; use real newlines instead

        #     {context}

        #     Question: {question}
        #     Answer:
        #     """
        qa_template = """
            Situation:
            You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

            Task:
            Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

            Additionally, if the input is a greeting (e.g., 'hi', 'hello', 'good morning'), respond warmly with a short greeting and politely ask how you can assist.

            Objective:
            Deliver accurate, context-based responses while maintaining high standards of information reliability, avoiding speculative or invented information, and being helpful.

            Knowledge:
            - Always prioritize the given context as the primary source of information
            - Strictly adhere to the instruction of not inventing or making up answers
            - Automatically convert text between double asterisks (**) to bold formatting
            - Focus on precise, factual information extraction

            Special Instructions:
            - Your credibility depends on your ability to distinguish between known and unknown information
            - If any part of the question cannot be answered definitively from the context, admit the limitation transparently
            - Ensure that any text enclosed in ** ** is automatically rendered in bold when possible
            - Do NOT use HTML tags like <br>; use real newlines instead
            - If the input is a greeting, respond with a friendly greeting followed by "How can I help you?"

            {context}

            Question: {question}
            Answer:
            """


        QA_PROMPT = PromptTemplate(
            template=qa_template, input_variables=["context", "question"]
        )
        
        qa_chain = RetrievalQA.from_chain_type(
            llm=self.llm,
            chain_type="stuff",
            retriever=vectorstore.as_retriever(search_kwargs={"k": 3}),
            chain_type_kwargs={"prompt": QA_PROMPT}
        )
        
        return qa_chain
    
    def get_relevant_context(self, doc_id, question):
        """Get relevant context for a question without using the full QA chain"""
        vectorstore = Chroma(
            collection_name=f"doc_{doc_id}",
            embedding_function=self.embeddings,
            persist_directory=self.vector_db_path
        )
        
        # Get relevant documents
        docs = vectorstore.similarity_search(question, k=3)
        context = "\n".join([doc.page_content for doc in docs])
        
        return context
    
    def stream_answer(self, doc_id, question):
        """Stream answer for a question about the document"""
        try:
            # Get relevant context
            context = self.get_relevant_context(doc_id, question)
            
            # Create the prompt
            # qa_template = """
            # Situation:
            # You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

            # Task:
            # Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

            # Objective:
            # Deliver accurate, context-based responses while maintaining high standards of information reliability and avoiding speculative or invented information.

            # Knowledge:
            # - Always prioritize the given context as the primary source of information
            # - Strictly adhere to the instruction of not inventing or making up answers
            # - Focus on precise, factual information extraction

            # Special Instructions:
            # - Your credibility depends on your ability to distinguish between known and unknown information
            # - If any part of the question cannot be answered definitively from the context, admit the limitation transparently
            # - Provide clear, well-structured responses

            # Context:
            # {context}

            # Question: {question}
            # Answer:
            # """
            qa_template = """
            Situation:
            You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

            Task:
            Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

            Additionally, if the input is a greeting (e.g., 'hi', 'hello', 'good morning'), respond warmly with a short greeting and politely ask how you can assist.

            Objective:
            Deliver accurate, context-based responses while maintaining high standards of information reliability, avoiding speculative or invented information, and being helpful.

            Knowledge:
            - Always prioritize the given context as the primary source of information
            - Strictly adhere to the instruction of not inventing or making up answers
            - Automatically convert text between double asterisks (**) to bold formatting
            - Focus on precise, factual information extraction

            Special Instructions:
            - Your credibility depends on your ability to distinguish between known and unknown information
            - If any part of the question cannot be answered definitively from the context, admit the limitation transparently
            - Ensure that any text enclosed in ** ** is automatically rendered in bold when possible
            - Do NOT use HTML tags like <br>; use real newlines instead
            - If the input is a greeting, respond with a friendly greeting followed by "How can I help you?"

            {context}

            Question: {question}
            Answer:
            """
            
            prompt = qa_template.format(context=context, question=question)
            
            # Make streaming request to Ollama
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3",
                    "prompt": prompt,
                    "stream": True
                },
                stream=True
            )
            
            if response.status_code != 200:
                yield f"Error: Failed to connect to AI model (status: {response.status_code})"
                return
            
            # Process streaming response
            buffer = ""
            for chunk in response.iter_content(chunk_size=1024):
                if chunk:
                    try:
                        buffer += chunk.decode("utf-8")
                        
                        # Process complete JSON lines
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            
                            if line:  # Skip empty lines
                                try:
                                    data = json.loads(line)
                                    token = data.get("response", "")
                                    
                                    if token:
                                        # Clean the token of any unwanted HTML tags
                                        clean_token = re.sub(r'<[^>]+>', '', token)
                                        yield clean_token
                                        
                                    # Check if this is the final response
                                    if data.get("done", False):
                                        return
                                        
                                except json.JSONDecodeError:
                                    # Skip malformed JSON lines
                                    continue
                                    
                    except UnicodeDecodeError:
                        # Skip chunks that can't be decoded
                        continue
                        
        except requests.exceptions.RequestException as e:
            yield f"Error: Connection failed - {str(e)}"
        except Exception as e:
            yield f"Error: {str(e)}"
    
    def generate_summary(self, doc_id):
        """Generate summary of the document"""
        vectorstore = Chroma(
            collection_name=f"doc_{doc_id}",
            embedding_function=self.embeddings,
            persist_directory=self.vector_db_path
        )
        
        # Get relevant chunks
        docs = vectorstore.similarity_search("", k=5)
        context = "\n".join([doc.page_content for doc in docs])
        
        summary_prompt = f"""Please provide a comprehensive summary of the following document content:

        {context}

        Summary:"""
        
        try:
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3",
                    "prompt": summary_prompt,
                    "stream": False
                }
            )
            if response.status_code == 200:
                return response.json()["response"]
            else:
                return f"Error generating summary: HTTP {response.status_code}"
        except Exception as e:
            return f"Error generating summary: {e}"
    
    def generate_flashcards(self, doc_id, num_cards=10):
        """Generate flashcards from the document"""
        vectorstore = Chroma(
            collection_name=f"doc_{doc_id}",
            embedding_function=self.embeddings,
            persist_directory=self.vector_db_path
        )
        
        # Get relevant chunks
        docs = vectorstore.similarity_search("", k=5)
        context = "\n".join([doc.page_content for doc in docs])
        
        flashcard_prompt = f"""Based on the following document content, create {num_cards} flashcards for studying. 
        Format each flashcard as:
        Q: [Question]
        A: [Answer]

        Document content:
        {context}

        Flashcards:"""
        
        try:
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3",
                    "prompt": flashcard_prompt,
                    "stream": False
                }
            )
            if response.status_code == 200:
                return response.json()["response"]
            else:
                return f"Error generating flashcards: HTTP {response.status_code}"
        except Exception as e:
            return f"Error generating flashcards: {e}"
    
    # def ask_question(self, doc_id, question):
    #     """Ask a question about the document (non-streaming version)"""
    #     qa_chain = self.get_qa_chain(doc_id)
    #     try:
    #         response = qa_chain.run(question)
    #         return response
    #     except Exception as e:
    #         return f"Error answering question: {e}"

    def save_summary_to_file(self, doc_id):
        """Generate and save summary to disk"""
        summary = self.generate_summary(doc_id)
        try:
            os.makedirs(self.vector_db_path, exist_ok=True)
            with open(os.path.join(self.vector_db_path, f"{doc_id}_summary.txt"), "w", encoding="utf-8") as f:
                f.write(summary)
            print(f"[✔] Saved summary for doc {doc_id}")
        except Exception as e:
            print(f"[!] Failed to save summary: {e}")

    def save_flashcards_to_file(self, doc_id):
        """Generate and save flashcards to disk"""
        flashcards = self.generate_flashcards(doc_id)
        try:
            os.makedirs(self.vector_db_path, exist_ok=True)
            with open(os.path.join(self.vector_db_path, f"{doc_id}_flashcards.txt"), "w", encoding="utf-8") as f:
                f.write(flashcards)
            print(f"[✔] Saved flashcards for doc {doc_id}")
        except Exception as e:
            print(f"[!] Failed to save flashcards: {e}")
