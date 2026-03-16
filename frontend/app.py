import streamlit as st
import requests
import yaml
from pathlib import Path

# Load Config
config_path = Path(__file__).parent.parent / "config.yml"
try:
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
except Exception as e:
    st.error(f"Could not load config.yml: {e}")
    config = {}

# Backend URL
BACKEND_URL = config.get("api", {}).get("backend_url", "http://localhost:8000")

st.set_page_config(page_title="SmartQuizzer", layout="wide")

# Initialize Session State
if 'user_token' not in st.session_state:
    st.session_state['user_token'] = None
if 'user_id' not in st.session_state:
    st.session_state['user_id'] = None
if 'user_email' not in st.session_state:
    st.session_state['user_email'] = None

def login_user(email, password):
    try:
        response = requests.post(f"{BACKEND_URL}/auth/login", json={"email": email, "password": password})
        if response.status_code == 200:
            data = response.json()
            st.session_state['user_token'] = data['idToken']
            st.session_state['user_id'] = data['localId']
            st.session_state['user_email'] = data['email']
            
            # Fetch profile to check admin status
            profile = get_user_profile(data['localId'])
            if profile:
                st.session_state['is_admin'] = profile.get("is_admin", False)
            else:
                st.session_state['is_admin'] = False
                
            st.success("Login Successful!")
            st.rerun()
        else:
            st.error(f"Login Failed: {response.json().get('detail', 'Unknown error')}")
    except Exception as e:
        st.error(f"Error connecting to backend: {e}")

def signup_user(email, password, username):
    try:
        response = requests.post(f"{BACKEND_URL}/auth/signup", json={"email": email, "password": password, "username": username})
        if response.status_code == 200:
            st.success("Account created successfully! Please login.")
        else:
            st.error(f"Signup Failed: {response.json().get('detail', 'Unknown error')}")
    except Exception as e:
        st.error(f"Error connecting to backend: {e}")

def get_user_profile(user_id):
    try:
        response = requests.get(f"{BACKEND_URL}/auth/user/{user_id}")
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None

# Navigation
if st.session_state['user_token']:
    st.sidebar.title(f"Welcome, {st.session_state['user_email']}")
    if st.sidebar.button("Logout"):
        st.session_state['user_token'] = None
        st.session_state['user_id'] = None
        st.session_state['is_admin'] = False
        st.rerun()

    nav_options = ["Home", "Profile", "Upload & Generate", "Take Quiz"]
    if st.session_state.get('is_admin'):
        nav_options.append("Admin Dashboard")
        
    options = st.sidebar.radio("Go to", nav_options)

    if options == "Home":
        st.title("SmartQuizzer Dashboard")
        st.write("Welcome to your adaptive quiz dashboard.")
        # Dashboard stats could go here

    elif options == "Profile":
        st.header("User Profile")
        profile = get_user_profile(st.session_state['user_id'])
        
        if profile:
            st.subheader(f"Username: {profile.get('username', 'N/A')}")
            st.text(f"Email: {profile.get('email', 'N/A')}")
            
            # Edit Profile Form
            st.markdown("---")
            st.subheader("Customize Your Experience")
            
            with st.form("profile_form"):
                # Difficulty Level
                current_difficulty = profile.get("difficulty_level", "Medium")
                new_difficulty = st.selectbox(
                    "Preferred Difficulty Level", 
                    ["Easy", "Medium", "Hard"],
                    index=["Easy", "Medium", "Hard"].index(current_difficulty) if current_difficulty in ["Easy", "Medium", "Hard"] else 1
                )
                
                # Subjects of Interest
                # Predefined list of subjects for now, can be expanded
                all_subjects = ["Mathematics", "Physics", "Chemistry", "History", "Geography", "Computer Science", "Literature", "General Knowledge"]
                current_subjects = profile.get("subjects_of_interest", [])
                new_subjects = st.multiselect(
                    "Subjects of Interest",
                    all_subjects,
                    default=[s for s in current_subjects if s in all_subjects]
                )
                
                submitted = st.form_submit_button("Save Profile")
                
                if submitted:
                    try:
                        update_payload = {
                            "difficulty_level": new_difficulty,
                            "subjects_of_interest": new_subjects
                        }
                        response = requests.put(
                            f"{BACKEND_URL}/auth/user/{st.session_state['user_id']}",
                            json=update_payload
                        )
                        if response.status_code == 200:
                            st.success("Profile Updated Successfully!")
                            st.rerun() # Refresh to show new data
                        else:
                            st.error(f"Update failed: {response.json().get('detail')}")
                    except Exception as e:
                        st.error(f"Error updating profile: {e}")
            
            # Show Quiz History
            st.markdown("---")
            st.subheader("Performance Analytics")
            try:
                # We need a new endpoint to get history, but let's assume we can fetch it or just inform the user
                # Actually, Firebase handles it, so we'll fetch from a new backend endpoint
                history_resp = requests.get(f"{BACKEND_URL}/auth/user/{st.session_state['user_id']}/history")
                if history_resp.status_code == 200:
                    history = history_resp.json()
                    if history:
                        import pandas as pd
                        df = pd.DataFrame(history)
                        # Format date
                        df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m-%d %H:%M')
                        # Select columns to show
                        cols = ['date', 'score', 'total', 'accuracy', 'avg_response_time', 'type']
                        display_df = df[[c for c in cols if c in df.columns]]
                        st.dataframe(display_df, use_container_width=True)
                        
                        # Simple metrics
                        avg_acc = display_df['accuracy'].mean()
                        st.metric("Overall Average Accuracy", f"{avg_acc:.1f}%")
                    else:
                        st.info("No quiz history found yet. Take a quiz to see your analytics!")
            except Exception as e:
                st.warning("Could not load performance history.")
        else:
            st.warning("Could not load profile.")

    elif options == "Upload & Generate":
        st.header("Upload Content")
        uploaded_file = st.file_uploader("Upload a PDF or Text file", type=["pdf", "txt"])
        
        if uploaded_file and st.button("Upload to Knowledge Base"):
            with st.spinner("Processing..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    data = {"user_id": st.session_state['user_id']}
                    
                    response = requests.post(f"{BACKEND_URL}/api/ingest", files=files, data=data)
                    
                    if response.status_code == 200:
                        st.success(f"File uploaded! ID: {response.json().get('doc_id')}")
                    else:
                        st.error(f"Upload failed: {response.json().get('detail')}")
                except Exception as e:
                    st.error(f"Error: {e}")
        
        st.markdown("---")
        st.subheader("My Knowledge Base")
        # List Documents
        try:
            response = requests.get(f"{BACKEND_URL}/api/documents/{st.session_state['user_id']}")
            if response.status_code == 200:
                docs = response.json()
                if docs:
                    for doc in docs:
                        with st.expander(f"📄 {doc.get('filename')} ({doc.get('chunks_count')} chunks)"):
                            st.write(f"**ID:** {doc.get('id')}")
                            st.write(f"**Uploaded:** {doc.get('upload_timestamp')}")
                            
                            if st.button("View Content", key=f"btn_{doc.get('id')}"):
                                try:
                                    doc_details = requests.get(f"{BACKEND_URL}/api/document/{st.session_state['user_id']}/{doc.get('id')}").json()
                                    chunks = doc_details.get("chunks", [])
                                    st.write("### Extracted Content Chunks")
                                    for i, chunk in enumerate(chunks):
                                        st.text_area(f"Chunk {i+1}", chunk, height=100)
                                except Exception as e:
                                    st.error(f"Could not load content: {e}")
                else:
                    st.info("No documents found. Upload one to get started!")
                    docs = [] # Ensure it's empty
            else:
                st.error("Failed to fetch documents.")
                docs = []
        except Exception as e:
            st.error(f"Error fetching docs: {e}")
            docs = []

        st.markdown("---")
        st.subheader("Generate Quiz")
        if docs:
            doc_options = {doc['filename']: doc['id'] for doc in docs}
            selected_filenames = st.multiselect("Select documents to include in the quiz", list(doc_options.keys()))
            
            col1, col2 = st.columns(2)
            with col1:
                quiz_difficulty = st.selectbox("Difficulty Override (Optional)", ["", "Easy", "Medium", "Hard"])
            with col2:
                question_count = st.slider("Number of Questions", min_value=1, max_value=20, value=5)
            
            if st.button("Generate Adaptive Quiz Profile", type="primary"):
                if not selected_filenames:
                    st.warning("Please select at least one document.")
                else:
                    selected_ids = [doc_options[f] for f in selected_filenames]
                    title_str = ", ".join(selected_filenames)
                    if len(title_str) > 40:
                        title_str = title_str[:37] + "..."
                        
                    payload = {
                        "user_id": st.session_state['user_id'],
                        "document_ids": selected_ids,
                        "max_questions": question_count,
                        "title": title_str
                    }
                    
                    with st.spinner("Saving Quiz Profile..."):
                        try:
                            response = requests.post(f"{BACKEND_URL}/api/quiz/profiles", json=payload)
                            if response.status_code == 200:
                                st.success("Quiz Profile created! Go to the 'Take Quiz' tab to start practicing.")
                            else:
                                st.error(f"Generation failed: {response.text}")
                        except Exception as e:
                            st.error(f"Error connecting to backend: {e}")
        else:
            st.info("Upload documents first to generate a quiz.")

    elif options == "Take Quiz":
        st.header("Adaptive Quiz Session")
        session_id = st.session_state.get('current_session_id')
        
        # --- VIEW 1: LOBBY (CARD UI) ---
        if not session_id:
            st.subheader("Your Saved Quiz Profiles")
            try:
                # Fetch reusable quiz profiles
                resp = requests.get(f"{BACKEND_URL}/api/quiz/profiles/{st.session_state['user_id']}")
                if resp.status_code == 200:
                    profiles = resp.json()
                    
                    if not profiles:
                         st.info("No saved quizzes found. Go to 'Upload & Generate' to create one.")
                    else:
                         # Render Cards
                         for p in profiles:
                             with st.container():
                                 with st.expander(f"📚 {p.get('title')} ({p.get('max_questions')} Questions)", expanded=True):
                                     st.write(f"**Target Documents:** {len(p.get('document_ids', []))}")
                                     st.write(f"**Created On:** {p.get('created_at', '')[:10]}")
                                     
                                     col1, col2 = st.columns(2)
                                     with col1:
                                         if st.button("Take Quiz", key=f"start_{p['id']}", type="primary"):
                                              payload = {
                                                  "user_id": st.session_state['user_id'],
                                                  "document_ids": p.get('document_ids', []),
                                                  "max_questions": p.get('max_questions', 5)
                                              }
                                              with st.spinner("Analyzing past performance & generating adaptive questions..."):
                                                  start_resp = requests.post(f"{BACKEND_URL}/api/quiz/session/start", json=payload)
                                                  if start_resp.status_code == 200:
                                                      data = start_resp.json()
                                                      st.session_state['current_session_id'] = data.get("session_id")
                                                      st.session_state['questions'] = data.get("questions", [])
                                                      st.session_state['session_completed'] = False
                                                      st.rerun()
                                                  else:
                                                      st.error("Failed to generate adaptive questions.")
                                     with col2:
                                         if st.button("Delete Profile", key=f"del_{p['id']}"):
                                              del_resp = requests.delete(f"{BACKEND_URL}/api/quiz/profiles/{p['id']}")
                                              if del_resp.status_code == 200:
                                                  st.success("Quiz Profile deleted.")
                                                  st.rerun()
                                              else:
                                                  st.error("Failed to delete profile.")
                else:
                    st.error(f"Failed to fetch profiles. Status: {resp.status_code}")
            except Exception as e:
                st.error(f"Error connecting to backend: {e}")
                
        # --- VIEW 2: TAKING THE BULK QUIZ OR VIEWING RESULTS ---
        else:
            if st.button("← Back to Lobby"):
                st.session_state['current_session_id'] = None
                st.session_state['session_completed'] = False
                st.session_state['results'] = None
                st.rerun()
                
            completed = st.session_state.get('session_completed', False)
            
            # VIEW: RESULTS
            if completed:
                st.subheader("Quiz Completed! 🎯")
                results_data = st.session_state.get('results', {})
                
                col1, col2 = st.columns(2)
                col1.metric("Final Score", f"{results_data.get('total_score', 0)} / {results_data.get('max_questions', 0)}")
                col2.metric("Accuracy", f"{results_data.get('accuracy', 0):.1f}%")
                
                st.markdown("### Detailed Feedback")
                for i, r in enumerate(results_data.get('results', [])):
                     with st.expander(f"Q{i+1}: {r.get('question_text')} - {'✅ Correct' if r.get('is_correct') else '❌ Incorrect'}", expanded=True):
                          st.write(f"**Your Answer:** {r.get('user_answer', 'Skipped')}")
                          if r.get('is_correct'):
                              st.success(r.get('feedback', ''))
                          else:
                              st.error(r.get('feedback', ''))
                              
                          # Feedback System for Bad AI Output
                          with st.form(f"fb_form_{r['question_id']}"):
                              st.write("🚩 **Report Issue with this Question**")
                              reason = st.selectbox("Reason:", ["Inaccurate Answer", "Bad/Confusing wording", "Out of context", "Other"], key=f"reason_{r['question_id']}")
                              details = st.text_area("Details (Optional):", key=f"details_{r['question_id']}")
                              if st.form_submit_button("Submit Report"):
                                   try:
                                       payload = {
                                           "user_id": st.session_state['user_id'],
                                           "session_id": session_id,
                                           "question_id": r['question_id'],
                                           "question_text": r['question_text'],
                                           "reason": reason,
                                           "details": details
                                       }
                                       requests.post(f"{BACKEND_URL}/api/quiz/feedback", json=payload)
                                       st.success("Report submitted to Admins!")
                                   except:
                                       st.error("Failed to report.")
                                       
                if st.button("Clear Session & Return Home", type="primary"):
                     st.session_state['current_session_id'] = None
                     st.session_state['session_completed'] = False
                     st.session_state['results'] = None
                     st.rerun()
                     
            # VIEW: TAKING THE QUIZ
            else:
                st.write("Please answer all questions below, then submit the quiz at the bottom of the page.")
                questions = st.session_state.get('questions', [])
                
                if not questions:
                    st.error("No questions found in this session.")
                else:
                    with st.form("bulk_quiz_form"):
                        # Dictionary to track responses before submission
                        responses = {}
                        
                        for i, q in enumerate(questions):
                            st.markdown(f"**Q{i+1}.** {q.get('question_text')}")
                            q_type = q.get('type')
                            q_id = q.get('id')
                            
                            # Render appropriate widget based on question type
                            if q_type == "mcq":
                                options = q.get('options', [])
                                responses[q_id] = st.radio("Select an option:", options, index=None, key=f"ans_{q_id}")
                            elif q_type == "tf":
                                responses[q_id] = st.radio("True or False:", ["True", "False"], index=None, key=f"ans_{q_id}")
                            elif q_type == "fitb":
                                responses[q_id] = st.text_input("Fill in the blank:", key=f"ans_{q_id}")
                            elif q_type == "short":
                                responses[q_id] = st.text_area("Your answer:", key=f"ans_{q_id}")
                                
                            st.markdown("---")
                            
                        # Single submission button for the entire form
                        submitted = st.form_submit_button("Submit Entire Quiz", type="primary")
                        
                        if submitted:
                            # Convert any None answers to empty strings
                            clean_responses = {k: (str(v) if v is not None else "") for k, v in responses.items()}
                            
                            payload = {"answers": clean_responses}
                            
                            with st.spinner("AI is grading your entire quiz..."):
                                try:
                                    ans_resp = requests.post(f"{BACKEND_URL}/api/quiz/session/{session_id}/submit_all", json=payload)
                                    if ans_resp.status_code == 200:
                                        data = ans_resp.json()
                                        st.session_state['session_completed'] = True
                                        st.session_state['results'] = data
                                        st.rerun()
                                    else:
                                        st.error(f"Submission failed: {ans_resp.text}")
                                except Exception as e:
                                    st.error(f"Error connecting to backend: {e}")

    elif options == "Admin Dashboard":
        st.header("Admin Dashboard")
        st.write("Welcome to the platform moderation and analytics control center.")
        
        # 1. Analytics Section
        st.subheader("Platform Analytics")
        try:
            analytics_resp = requests.get(f"{BACKEND_URL}/api/admin/analytics")
            if analytics_resp.status_code == 200:
                analytics = analytics_resp.json()
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total Users", analytics.get("total_users", 0))
                col2.metric("Knowledge Base Docs", analytics.get("total_documents", 0))
                col3.metric("Total Quizzes Taken", analytics.get("total_quiz_sessions", 0))
                col4.metric("Pending Flagged Questions", analytics.get("pending_feedbacks", 0))
            else:
                st.error("Failed to load analytics.")
        except Exception as e:
            st.error(f"Error fetching analytics: {e}")
            
        st.markdown("---")
        
        # 2. Moderation Queue
        st.subheader("Moderation Queue (Reported Issues)")
        try:
            feedbacks_resp = requests.get(f"{BACKEND_URL}/api/admin/feedbacks")
            if feedbacks_resp.status_code == 200:
                feedbacks = feedbacks_resp.json()
                if not feedbacks:
                    st.success("🎉 No pending reports! The system is fully moderated.")
                else:
                    for fb in feedbacks:
                        with st.expander(f"Report: {fb.get('reason')} - {fb.get('timestamp')[:10]}"):
                            st.write(f"**Question ID:** `{fb.get('question_id')}`")
                            st.write(f"**Question Text:** {fb.get('question_text')}")
                            if fb.get('details'):
                                st.info(f"**User Notes:** {fb.get('details')}")
                                
                            col1, col2 = st.columns(2)
                            feedback_id = fb.get('feedback_id')
                            
                            with col1:
                                if st.button("Dismiss Report (Ignore)", key=f"dismiss_{feedback_id}"):
                                    res = requests.put(f"{BACKEND_URL}/api/admin/feedbacks/{feedback_id}/resolve?action=dismissed")
                                    if res.status_code == 200:
                                        st.success("Report dismissed.")
                                        st.rerun()
                            with col2:
                                if st.button("Delete Question from Bank", type="primary", key=f"del_{feedback_id}"):
                                    # In a full system, you'd also delete the question from the quiz/bank.
                                    # For this prototype, we'll mark the report as resolved/deleted to clear the queue.
                                    res = requests.put(f"{BACKEND_URL}/api/admin/feedbacks/{feedback_id}/resolve?action=question_deleted")
                                    if res.status_code == 200:
                                        st.success("Report resolved and question marked deleted.")
                                        st.rerun()
            else:
                 st.error("Failed to load feedbacks.")
        except Exception as e:
            st.error(f"Error fetching feedbacks: {e}")
            
else:
    st.title("SmartQuizzer: Login / Signup")
    tab1, tab2 = st.tabs(["Login", "Signup"])

    with tab1:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_pass")
        if st.button("Login"):
            login_user(email, password)

    with tab2:
        new_email = st.text_input("Email", key="signup_email")
        new_username = st.text_input("Username", key="signup_user")
        new_password = st.text_input("Password", type="password", key="signup_pass")
        if st.button("Signup"):
            signup_user(new_email, new_password, new_username)
