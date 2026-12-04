"""Seed official Kampala University knowledge into the knowledge base.

Extracted from official university brochures and documents (June 2019/2020 onward):
- Kampala University "Original" (The Capital's Chartered University)
- Ggaba Main Campus, Masaka, Jinja, Mutundwe Nursing & Graduate School, Luweero
- Complete fees structure: Undergraduate, Diploma, Certificate, Graduate, Inservice/Holiday
- Entry requirements (Direct, KCSE, Mature, Nursing)
- Official bank accounts and payment channels
- Student accommodation options and functional fees
"""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.knowledge_base.models import FAQ, Category, KnowledgeArticle, KnowledgeSource, Status

User = get_user_model()

SOURCES_DATA = [
    {
        "name": "Kampala University Official Fees Structure & Guidelines",
        "department": "Finance Office & Academic Registrar",
        "reference": "Kampala University Official Brochure 2019/2020",
        "url": "https://www.ku.ac.ug",
    },
    {
        "name": "Kampala University School of Nursing & Midwifery Guide",
        "department": "School of Nursing & Midwifery",
        "reference": "Mutundwe Campus Admissions & Fees Prospectus",
        "url": "https://www.ku.ac.ug",
    },
    {
        "name": "Kampala University Graduate School Directory",
        "department": "Graduate School",
        "reference": "Mutundwe Campus Kigagga Zone Postgraduate Prospectus",
        "url": "https://www.ku.ac.ug",
    },
    {
        "name": "Kampala University Inservice & Holiday Programme Guide",
        "department": "Faculty of Education",
        "reference": "Inservice / Holiday Sessions Guide (May, Aug, Dec)",
        "url": "https://www.ku.ac.ug",
    },
    {
        "name": "Kampala University Campuses & Administration Directory",
        "department": "Office of the Academic Registrar",
        "reference": "Official Campus and Regional Offices Directory",
        "url": "https://www.ku.ac.ug",
    },
]

ARTICLES_DATA = [
    {
        "title": "Kampala University Overview, Accreditations and Campuses",
        "slug": "kampala-university-overview-campuses",
        "category_slug": "campus",
        "source_name": "Kampala University Campuses & Administration Directory",
        "summary": "Official directory of Kampala University campuses, contacts, accreditations, and regional offices in Uganda, Kenya, and Rwanda.",
        "content": """# Kampala University Overview & Campuses

Kampala University "ORIGINAL" (The Capital's Chartered University) is a fully chartered private university in Uganda.

**Motto:** We Strive for Excellence  
**Postal Address:** P.O. Box 25454, Kampala - Uganda  
**Website:** www.ku.ac.ug  
**General Email:** ar@ku.ac.ug  

---

### Campuses & Locations
1. **Main Campus (Ggaba - Kampala):**
   - Location: Located by the Lake Shores at Ggaba, Kawuku Ggaba bypass.
   - Telephone Contacts: +256 783 655 287 / +256 393 111 294 / +256 772 450 601
   - Key Offices: Academic Registrar, Financial Controller, Vice-Chancellor.

2. **Masaka Campus:**
   - Location: New Kkumbu-Kyotera-Mutukula Road.
   - Telephone Contacts: +256 772 450 601 / +256 783 655 287 / +256 393 111 294
   - Bank Account: DFCU Bank Masaka Campus A/C No. 01033500247634

3. **Jinja Campus:**
   - Location: Jinja-Iganga Highway near Mailo Mbiiri.
   - Telephone Contacts: +256 783 655 287 / +256 772 450 601 / +256 434 123 549
   - Bank Account: Tropical Bank Jinja Branch A/C No. 0020104031

4. **School of Nursing & Midwifery (Mutundwe Campus):**
   - Location: Mutundwe Campus, Kampala.
   - Telephone Contacts: +256 392 107 157 / +256 702 115 272 / +256 772 050 177 / +256 780 683 971
   - Postal Address: P.O. Box 30363
   - Email: nhs@ku.ac.ug
   - Bank Account: DFCU Bank Nsambya Branch A/C No. 01103500263021

5. **Graduate School (Mutundwe Campus Kigagga Zone):**
   - Location: Mutundwe Campus Kigagga Zone, Kampala.
   - Telephone Contacts: +256 392 107 157 / +256 788 464 853 / +256 783 655 287 / +256 706 484 389
   - Postal Address: P.O. Box 30363
   - Email: graduateschool@ku.ac.ug
   - Bank Account: ECO Bank Ndeeba Branch A/C No. 0011036100443501

6. **Luweero Campus:**
   - Location: Luweero.
   - Telephone Contacts: +256 772 450 601 / +256 783 655 287

---

### Regional Offices & Liaison Contacts (East Africa)
- **Nairobi (Kenya):** Park View Tower 2nd Floor, Nairobi. Tel: +254 20 803 3000
- **Kisumu (Kenya):** St. Stephen Cathedral Counselling Centre next to Nyanza Provincial Police HQ, Agha Khan Walk. Tel: +254 724 608 950 / +254 772 420 201
- **Rift Valley (Kenya):** Tel: +254 722 668 363
- **Siaya (Kenya):** Tel: +254 720 075 255
- **Western Province Office (Kenya):** Tel: +254 714 848 550
- **Katito (Kenya):** Tel: +254 721 297 744
- **Western Region Office (Kenya):** Tel: +254 735 835 897
- **Murang'a Office (Kenya):** Tel: +254 721 823 784 / +254 721 671 547 / 0713 363 030
- **Kigali (Rwanda):** Remera Street. Tel: +250 788 491 333 / +250 783 655 287

---

### Government Student Loans Scheme
Kampala University is officially recognized among the few chartered private universities participating in the **Higher Education Government Students' Loans Scheme** provided by the Ministry of Education and Sports (Higher Education Students' Financing Board - HESFB) to support needy and eligible Ugandan scholars.""",
    },
    {
        "title": "Kampala University Official Bank Accounts and Payment Methods",
        "slug": "kampala-university-official-bank-accounts-payment-methods",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "summary": "Complete list of approved bank accounts and payment channels for tuition, functional fees, and hostel payments across Uganda, Kenya, and Rwanda.",
        "content": """# Official Kampala University Bank Accounts & Payment Methods

All fees must be deposited directly into designated Kampala University bank accounts or paid via bank draft. **Do not pay cash to any individual.**

### Mode of Payment
1. **Bank Drafts:** Written in the exact name of **Kampala University**.
2. **Direct Bank Deposit / Wire Transfer:** Using any of the authorized accounts below.

---

### Approved Bank Accounts

#### 1. General University Accounts (Uganda)
- **DFCU Bank (Nsambya Branch, Kampala):**
  - Account Number: **01103500263014**
  - Currency: UGX
  - Use: General tuition & functional fees
- **Equity Bank Uganda:**
  - Account Number: **1034200315367**
  - Currency: UGX (Uganda Shillings)
- **Centenary Bank (Kabalagala Branch):**
  - Account Number: **3310017224**
  - Currency: UGX
- **Centenary Bank (Wobulenzi Branch):**
  - Account Number: **3510400069**
  - Currency: UGX

#### 2. Regional & Campus Specific Accounts
- **Kampala University Jinja Campus:**
  - Bank: Tropical Bank (Jinja Branch)
  - Account Number: **0020104031**
- **Kampala University Masaka Campus:**
  - Bank: DFCU Bank (Masaka)
  - Account Number: **01033500247634**
- **School of Nursing & Midwifery (Mutundwe Campus):**
  - Bank: DFCU Bank (Nsambya Branch)
  - Account Number: **01103500263021**
- **Graduate School (Mutundwe Campus Kigagga Zone):**
  - Bank: ECO Bank (Ndeeba Branch)
  - Account Number: **0011036100443501**

#### 3. Kenya & Rwanda Currency Accounts
- **Equity Bank Kenya:**
  - Account Number: **1034200315389** (Kenya Shillings - KES)
- **KCB Bank Kenya:**
  - Account Number: **2200279566** (Kenya Shillings - KES)
- **Co-operative Bank:**
  - Account Number: **01120004520800** (Account Name: AL-HAJ PROF. BADRU D. KATEREGGA)
- **Equity Bank Rwanda:**
  - Account Number: **4002211163135** (Rwandan Francs - RWF)
  - Account Number: **4002211163136** (US Dollars - USD)

---

### Financial Controller Contact
For verification of deposits, fee clearance, or billing enquiries:
- **Office of the Financial Controller:** +256 393 111 294 / +256 772 450 601""",
    },
    {
        "title": "Kampala University Undergraduate and Diploma Fees Structure",
        "slug": "kampala-university-undergraduate-diploma-fees-structure",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "summary": "Official tuition rates per semester for Bachelor's degrees, Diplomas, and Certificates, alongside mandatory functional and accommodation fees.",
        "content": """# Official Tuition & Functional Fees Structure (Per Semester)

*Currency note: Fees are payable in Ugandan Shillings (UGX) by Ugandan students and in US Dollars (USD) by International Students.*

---

### Tuition Fees Per Semester (Degree / Diploma / Certificate)

| Programme / Course | Bachelor's Degree (UGX) | Diploma (UGX) | Certificate (UGX) |
|---|---|---|---|
| **Economics** | 1,124,000 | 710,000 | N/A |
| **Procurement & Supply Chain Management** | 1,025,000 | 745,000 | 635,000 |
| **Business Administration** | 962,300 | 703,750 | 629,500 |
| **Business Computing** | 1,022,800 | 734,000 | 629,500 |
| **Computer Science & Information Tech** | 1,022,800 | 734,000 | 629,500 |
| **Environmental Management** | 926,000 | 697,700 | 692,750 |
| **Environmental Science & Technology** | 1,124,000 | 712,000 | 712,000 |
| **Administrative & Secretarial Studies** | 926,000 | 697,700 | 692,750 |
| **Leisure, Tourism & Hotel Management** | 926,000 | 709,800 | 642,150 |
| **Human Resource Management** | 956,250 | 727,950 | 705,400 |
| **Credit Management** | 1,124,000 | 827,500 | N/A |
| **Industrial Art & Design** | 926,000 | 734,000 | 692,750 |
| **Fashion Design** | 926,000 | 734,000 | 692,750 |
| **Interior Design** | 926,000 | 734,000 | 692,750 |
| **Journalism & Mass Communication** | 1,047,000 | 734,000 | 604,200 |
| **Social Work & Social Administration (SWASA)** | 805,000 | 727,950 | 692,750 |
| **Public Administration** | 926,000 | 727,950 | 690,000 |
| **Political Science** | 926,000 | 709,800 | N/A |
| **International Relations** | 926,000 | 709,800 | N/A |
| **Development Studies** | 956,250 | 727,950 | 705,400 |
| **Guidance & Counselling** | 926,000 | 855,000 | 734,000 |
| **Arts with Education** | 805,000 | 734,000 | N/A |
| **Science with Education** | 926,000 | 855,000 | N/A |
| **Science in Agriculture** | 1,124,000 | 712,000 | 712,000 |
| **Science in Agriculture with Education** | 1,124,000 | 712,000 | 712,000 |
| **Agriculture & Community Development** | 1,124,000 | 712,000 | 712,000 |
| **Science in Public Health** | 1,615,000 | 1,300,000 | N/A |
| **Film Making** | 2,500,000 | 2,000,000 | 1,100,000 |
| **Arts in Music** | 805,000 | 727,950 | 692,750 |

---

### Special Courses & Certifications
- **CISCO - CCNA:** UGX 550,000
- **Pre-University / Bridge Course:** UGX 425,000 (Compulsory for 8-4-4 education system students and advised applicants)
- **Higher Education Certificate (HEC):** UGX 780,000
- **English Proficiency Course:** $150 USD

---

### Mandatory Functional Fees
- **Admission Fee (paid once):** UGX 100,000
- **Registration Fee (per semester):** UGX 50,000
- **Examination Fee (per semester):** UGX 100,000
- **Computer Lab Fee (per year):** UGX 60,000 *(Computer classes are compulsory in all areas of study)*
- **Identity Card Fee:** UGX 50,000
- **Students Guild Fee (per semester):** UGX 30,000
- **Library Fee (per semester):** UGX 40,000
- **Development Fee (per semester):** UGX 60,000
- **National Council for Higher Education (NCHE) Fee (per year):** UGX 20,500
- **Bus Fee (per semester):** UGX 50,000
- **Sports Fee:** UGX 30,000
- **Meals (optional board):** UGX 500,000

---

### Accommodation & Hostels (Per Semester)
- **General Rooms for 8 Students:** UGX 350,000
- **Special Rooms for 4 Students:** UGX 400,000
- **Special Rooms for 3 Students:** UGX 450,000
- **General Rooms for 2 Students:** UGX 500,000""",
    },
    {
        "title": "Kampala University Admission and Entry Requirements",
        "slug": "kampala-university-admission-entry-requirements",
        "category_slug": "admissions",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "summary": "Direct, indirect, diploma, mature age, and KCSE grade entry requirements for certificate, diploma, and degree programmes.",
        "content": """# Kampala University Entry Requirements & Admission Criteria

Kampala University admits qualified Ugandan, East African, and international students under established academic guidelines.

---

### 1. Direct Entry Requirements (Uganda 'A' and 'O' Levels)
- **Bachelor's Degree:**
  - Uganda Advanced Certificate of Education (UACE / A-Level) with at least **2 Principal Passes** and **1 Subsidiary Pass**.
  - Plus at least **5 passes** at Uganda Certificate of Education (UCE / O-Level).
- **Diploma Programme:**
  - UACE (A-Level) with at least **1 Principal Pass** and **2 Subsidiary Passes**.
  - Plus at least **5 passes** at O-Level (UCE) *(Except Education which may require specific subject combinations)*.
- **Certificate Programme:**
  - At least **3 passes** at UCE (O-Level).

---

### 2. Kenyan Qualifications (KCSE Equivalencies)
- **Bachelor's Degree:** KCSE mean grade of **C+ (plus)** and above.
- **Diploma Programme:** KCSE mean grade of **C (plain)** and above.
- **Certificate Programme:** KCSE mean grade of **D+ (plus)** or equivalent.

---

### 3. Indirect & Alternative Entry Routes
- **Diploma Holders:** A recognized Diploma from an accredited institution allows direct entry into relevant Bachelor's degree programmes.
- **Mature Age Entry:** Candidates who sit and pass the recognized Mature Age Entry Examination with at least **50% pass mark**.
- **Pre-University / Bridge Course:**
  - Tuition: UGX 425,000
  - Compulsory for all candidates from the Kenyan **8-4-4 education system** transitioning to undergraduate degree study in Uganda, as well as students advised by the Academic Registrar.
- **Higher Education Certificate (HEC):** Tuition UGX 780,000. Provides an accredited bridging pathway into undergraduate study for students who need additional qualifications.

---

### 4. Mandatory Digital Literacy
- Computer classes are integral and **compulsory in all areas of study** at Kampala University to prepare graduates for professional work.""",
    },
    {
        "title": "Kampala University School of Nursing & Midwifery Guide",
        "slug": "kampala-university-school-of-nursing-midwifery-guide",
        "category_slug": "academics",
        "source_name": "Kampala University School of Nursing & Midwifery Guide",
        "summary": "Tuition, UNEB payments, admission requirements, and intake schedules for Certificate, Diploma, and Bachelor's programmes in Nursing and Midwifery at Mutundwe Campus.",
        "content": """# School of Nursing & Midwifery (Mutundwe Campus)

The School of Nursing and Midwifery offers nationally recognized nursing and midwifery qualifications accredited by the Uganda Nurses and Midwives Council (UNMC) and the Ministry of Education & Sports.

**Campus Location:** Mutundwe Campus, Kampala  
**Postal Address:** P.O. Box 30363, Kampala  
**Email:** nhs@ku.ac.ug  
**Telephone Contacts:** +256 392 107 157 / +256 702 115 272 / +256 772 050 177 / +256 780 683 971  
**Official Bank Account:** DFCU Bank (Nsambya Branch) A/C No. **01103500263021**  

---

### Intakes
- **January Intake**
- **July Intake**

---

### Programmes, Requirements & Tuition Structure

| Programme | Tuition (Per Sem UGX) | Other / UNEB Payments (Per Sem UGX) | Entry Requirements |
|---|---|---|---|
| **Certificate in Nursing** | 2,253,500 | 320,000 | At least 5 passes in English, Biology, Mathematics, Chemistry & Physics at O-Level (UCE) or equivalent. Student must be 18 years and above. |
| **Certificate in Midwifery** | 2,253,500 | 200,000 | At least 5 passes in English, Biology, Mathematics, Chemistry & Physics at O-Level (UCE) or equivalent. Student must be 18 years and above. |
| **Diploma in Nursing (Direct)** | 2,315,000 | 345,000 | Principal Pass in Biology & Subsidiary Pass in Chemistry at A-Level (or its equivalent). Duration: 3 years. |
| **Diploma in Midwifery (Direct)** | 2,315,000 | 230,000 | Principal Pass in Biology & Subsidiary Pass in Chemistry at A-Level (or its equivalent). Duration: 3 years. |
| **Diploma in Nursing & Midwifery (Extension / Top-up) - Hostellers** | 2,480,000 | 330,500 | Must hold an accredited Certificate in Nursing or Midwifery plus at least 2 years of professional working experience. |
| **Diploma in Nursing & Midwifery (Extension / Top-up) - Day Scholars** | 2,180,000 | 230,000 | Must hold an accredited Certificate in Nursing or Midwifery plus at least 2 years of professional working experience. |
| **Bachelor of Science in Nursing (Direct)** | Contact Faculty | Contact Faculty | At least 2 Principal Passes in Biology and Chemistry at A-Level. |
| **Bachelor of Science in Nursing (Extension / Top-up)** | Contact Faculty | Contact Faculty | Must hold a recognized Diploma in Nursing plus at least 2 years of clinical experience. |

*Note: Direct 'A' Level entry students entering the 3-year diploma must have a Principal pass in Biology and a Subsidiary pass in Chemistry.*""",
    },
    {
        "title": "Kampala University Graduate School Programmes and Fees",
        "slug": "kampala-university-graduate-school-programmes-fees",
        "category_slug": "academics",
        "source_name": "Kampala University Graduate School Directory",
        "summary": "Master's degrees and Postgraduate Diplomas tuition per semester at Mutundwe Campus Kigagga Zone.",
        "content": """# Kampala University Graduate School

The Graduate School offers Master's degrees and Postgraduate Diplomas designed for working professionals and researchers.

**Campus Location:** Mutundwe Campus Kigagga Zone, Kampala  
**Postal Address:** P.O. Box 30363, Kampala  
**Email:** graduateschool@ku.ac.ug  
**Telephone Contacts:** +256 392 107 157 / +256 788 464 853 / +256 783 655 287 / +256 706 484 389  
**Bank Account:** ECO Bank (Ndeeba Branch) A/C No. **0011036100443501**  

---

### Postgraduate Tuition Fees (Per Semester UGX)

#### Faculty of Education & Humanities
- **MA in Education Management:** UGX 1,430,000
- **MSc in Education (Special Needs Education):** UGX 2,211,000
- **MSc in Educational Psychology:** UGX 3,300,000
- **Master of Education (Language & Literature Teaching):** UGX 1,650,000
- **MA in Educational Foundations:** UGX 1,430,000
- **Postgraduate Diploma in Education (PGDE):** UGX 1,430,000
- **MA in Literature:** UGX 1,650,000
- **MA in History:** UGX 1,650,000
- **MA in Luganda Language & Literacy:** UGX 1,650,000

#### Business, Management & Economics
- **Master of Business Administration (MBA & Mgt):** UGX 1,793,000
- **MA in Human Resource Management:** UGX 1,793,000
- **MA in Public Administration & Management:** UGX 1,793,000
- **MA in Credit Management:** UGX 1,900,000
- **MA in Economic Policy & Planning:** UGX 1,566,400
- **MA in Project Planning & Management:** UGX 1,566,400
- **MA in Economics:** UGX 1,566,400

#### Computer Science & Information Technology
- **MSc in Information Technology:** UGX 2,024,000
- **MSc in Computer Science:** UGX 2,024,000
- **MSc in Information Science:** UGX 2,024,000
- **MSc in Computer Science with Education:** UGX 1,980,000
- **Postgraduate Diploma in Computer Science & IT:** UGX 2,024,000

#### Public Health, Sciences & Social Sciences
- **MA in Public Health:** UGX 2,200,000
- **MA in Health Services Management:** UGX 2,200,000
- **MA in Health Services Research:** UGX 2,200,000
- **MSc in Environmental Science & Technology:** UGX 2,090,000
- **MSc in Physics:** UGX 2,150,000
- **MA in Peace & Conflict Studies:** UGX 1,900,000
- **MA in Social Work & Social Administration (SWASA):** UGX 1,900,000
- **MA in Development Studies:** UGX 1,760,000
- **Postgraduate Diploma in Development Studies:** UGX 1,760,000
- **MA in Diplomacy & International Relations:** UGX 1,900,000
- **MA in Guidance & Counselling:** UGX 1,900,000
- **Postgraduate Diploma in Guidance & Counselling:** UGX 1,900,000
- **Postgraduate Diploma in HIV & AIDS Counselling:** UGX 1,900,000""",
    },
    {
        "title": "Kampala University Inservice and Holiday Programme for Teachers",
        "slug": "kampala-university-inservice-holiday-programme",
        "category_slug": "academics",
        "source_name": "Kampala University Inservice & Holiday Programme Guide",
        "summary": "Holiday session programmes for educators commencing every May, August, and December, including tuition in KSH and USH, admission rules, and duration.",
        "content": """# Inservice / Holiday Programme for Teachers

The Inservice / Holiday Programme enables practicing teachers to upgrade their qualifications without interrupting their teaching calendar.

**Sessions Schedule:**
Programmes commence during every school holiday session:
- **May Session**
- **August Session**
- **December Session**

---

### Tuition Fees Per Session

| Programme | KES (Kenya Shillings) | UGX (Uganda Shillings) |
|---|---|---|
| **Certificate in Early Childhood Education (ECE)** | 5,769 | 150,000 |
| **Diploma in Early Childhood Education (ECE)** | 7,692 | 200,000 |
| **Degree in Early Childhood Development** | 9,615 | 250,000 |
| **Diploma in Primary Education** | 5,769 | 150,000 |
| **Diploma in Secondary Education (Arts)** | 6,923 | 180,000 |
| **Diploma in Education (Sciences)** | 7,692 | 200,000 |
| **Bachelor of Arts Primary / Secondary Education** | 8,461 | 220,000 |
| **Bachelor of Science Education** | 10,769 | 280,000 |
| **Degree in Special Needs Education (SNE)** | 11,538 | 300,000 |

---

### Functional Fees (Per Session unless stated)
- **Admission Fee (paid once):** KES 3,846 / UGX 100,000
- **Registration Fee (per session):** KES 1,154 / UGX 30,000
- **Examination Fee (per session):** KES 1,923 / UGX 50,000
- **Computer Lab Fee (per session):** KES 769 / UGX 20,000
- **Identity Card Fee (paid per year):** KES 1,923 / UGX 50,000
- **Students Guild Fee (paid per year):** KES 769 / UGX 20,000
- **Development Fee (per session):** KES 1,540 / UGX 40,000
- **NCHE Regulatory Fee (paid per year):** KES 790 / UGX 20,500
- **Bus Fee (per session):** KES 962 / UGX 25,000
- **Sports Fee (per session):** UGX 10,000
- **Practical Classes (SNE, ECE, STS, Ind. Art) per session:** KES 780 / UGX 20,000
- **Accommodation & Meals:** KES 5,000 / UGX 180,000 per session

*Note: School Practice dates and requirements are communicated at the end of each session.*

---

### Admission Requirements & Duration for Holiday Teachers
1. **Diploma in Primary / Secondary Education:**
   - **Kenyans:** KCSE C (plain) & above at O-Level plus P1 Certificate. Duration: 7 Holidays.
   - **Ugandans:** Grade III Teacher Certificate, 2 Principal passes & 5 passes at O-Level. Duration: 8 Holidays.
2. **Degree in Primary Education:**
   - **Kenyans:** KCSE C+ and above at O-Level plus P1 Certificate. Duration: 10 Holidays.
   - **Ugandans:** Grade V / Diploma in Primary Education. Duration: 12 Holidays.
3. **Degree in Secondary Education:**
   - **Kenyans:** KCSE C+ and above at O-Level plus P1 Certificate. Duration: 10 Holidays.
   - **Ugandans:** Diploma in Education or A-Level 2 Principal passes + 5 Credits at O-Level. Duration: 10 Holidays.""",
    },
]

FAQS_DATA = [
    {
        "question": "What are the tuition fees for undergraduate degrees at Kampala University?",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "tuition, fees, undergraduate, degree, how much, cost, semester, ku",
        "answer": """Tuition fees per semester for undergraduate degrees at Kampala University include:
- Social Work & Social Administration (SWASA): UGX 805,000
- Arts with Education: UGX 805,000
- Arts in Music: UGX 805,000
- Public Administration / Political Science / International Relations: UGX 926,000
- Science with Education: UGX 926,000
- Industrial Art & Design / Fashion Design / Interior Design: UGX 926,000
- Environmental Management / Secretarial Studies / Guidance & Counselling: UGX 926,000
- Business Administration: UGX 962,300
- Development Studies / Human Resource Management: UGX 956,250
- Business Computing: UGX 1,022,800
- Computer Science & Information Technology: UGX 1,022,800
- Procurement & Supply Chain Management: UGX 1,025,000
- Journalism & Mass Communication: UGX 1,047,000
- Economics / Credit Management: UGX 1,124,000
- Science in Agriculture / Environmental Science & Tech: UGX 1,124,000
- Science in Public Health: UGX 1,615,000
- Film Making: UGX 2,500,000
*Ugandan students pay in UGX; international students pay in USD.*""",
    },
    {
        "question": "How much is tuition for Computer Science and Information Technology?",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "computer science, information technology, it, cs, tuition, fees, cost",
        "answer": """For Computer Science & Information Technology:
- Bachelor's Degree: UGX 1,022,800 per semester
- Diploma: UGX 734,000 per semester
- Certificate: UGX 629,500 per semester
- CISCO - CCNA Certification: UGX 550,000
- MSc in Computer Science / Information Technology / Information Science: UGX 2,024,000 per semester (Graduate School)
- Postgraduate Diploma in CS & IT: UGX 2,024,000 per semester.""",
    },
    {
        "question": "What are the admission requirements for a Bachelor's degree?",
        "category_slug": "admissions",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "admission, entry requirements, bachelor, degree, a level, qualifications, apply",
        "answer": """To join a Bachelor's degree programme at Kampala University:
1. **Direct Entry (Uganda):** Uganda Advanced Certificate of Education (UACE / A-Level) with at least 2 Principal Passes and 1 Subsidiary Pass, plus at least 5 passes at O-Level (UCE).
2. **Kenyan Applicants:** Minimum KCSE mean grade of C+ (plus).
3. **Diploma Holders:** A recognized Diploma from an accredited institution.
4. **Mature Age Entry:** Pass the recognized Mature Age Entry examination with at least 50%.
*Note: Students from the 8-4-4 system take the compulsory Pre-University bridging course (UGX 425,000).*""",
    },
    {
        "question": "What are the admission requirements for Diploma programmes?",
        "category_slug": "admissions",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "diploma, admission requirements, entry, qualifications, join diploma",
        "answer": """To join a Diploma programme at Kampala University:
1. **Direct Entry:** UACE (A-Level) with at least 1 Principal Pass and 2 Subsidiary Passes, plus at least 5 passes at O-Level (UCE) (except Education which has specific subject rules).
2. **Kenyan Applicants:** KCSE mean grade of C (plain) and above.
3. **Certificate Holders:** An accredited Certificate in a relevant field.""",
    },
    {
        "question": "What are the entry requirements for Kenyan students with KCSE?",
        "category_slug": "admissions",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "kcse, kenya, kenyan students, entry requirements, grades, 8-4-4, c plus",
        "answer": """Admission criteria for applicants with Kenyan KCSE qualifications:
- **Bachelor's Degree:** KCSE mean grade of C+ (plus) and above.
- **Diploma Programme:** KCSE mean grade of C (plain) and above.
- **Certificate Programme:** KCSE mean grade of D+ (plus) or equivalent.
- **Pre-University Bridging Course:** Compulsory for all 8-4-4 Education System students entering university programmes (tuition: UGX 425,000).""",
    },
    {
        "question": "What are the official Kampala University bank account numbers for paying fees?",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "bank account, pay fees, payment, dfcu, equity, centenary, kcb, bank draft",
        "answer": """Official Kampala University bank accounts include:
- **DFCU Bank (Nsambya Branch, Main):** A/C No. 01103500263014 (General Tuition, UGX)
- **Equity Bank Uganda:** A/C No. 1034200315367 (UGX)
- **Centenary Bank (Kabalagala Branch):** A/C No. 3310017224
- **Centenary Bank (Wobulenzi Branch):** A/C No. 3510400069
- **Jinja Campus (Tropical Bank Jinja):** A/C No. 0020104031
- **Masaka Campus (DFCU Bank Masaka):** A/C No. 01033500247634
- **School of Nursing Mutundwe (DFCU Nsambya):** A/C No. 01103500263021
- **Graduate School Mutundwe (ECO Bank Ndeeba):** A/C No. 0011036100443501
- **Equity Bank Kenya:** A/C No. 1034200315389 (KES)
- **KCB Bank Kenya:** A/C No. 2200279566 (KES)
- **Co-operative Bank:** A/C No. 01120004520800 (Al-Haj Prof. Badru D. Kateregga)
- **Equity Bank Rwanda:** A/C No. 4002211163135 (RWF) / A/C No. 4002211163136 (USD)
*Bank drafts should be made payable to "Kampala University". Cash payments to individuals are strictly prohibited.*""",
    },
    {
        "question": "What are the functional fees at Kampala University?",
        "category_slug": "fees",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "functional fees, registration fee, examination fee, computer fee, library, guild, nche",
        "answer": """Functional fees at Kampala University are:
- Admission fee (paid once): UGX 100,000
- Registration fee (per semester): UGX 50,000
- Examination fee (per semester): UGX 100,000
- Computer Lab fee (per year): UGX 60,000
- Identity Card fee: UGX 50,000
- Students Guild fee (per semester): UGX 30,000
- Library fee (per semester): UGX 40,000
- Development fee (per semester): UGX 60,000
- NCHE fee (paid per year): UGX 20,500
- Bus fee (per semester): UGX 50,000
- Sports fee: UGX 30,000
- Meals (optional catered board): UGX 500,000 per semester.""",
    },
    {
        "question": "What are the hostel and accommodation options and fees at Kampala University?",
        "category_slug": "accommodation",
        "source_name": "Kampala University Official Fees Structure & Guidelines",
        "keywords": "hostel, accommodation, rooms, housing, rent, stay, sleep, hall of residence",
        "answer": """Kampala University offers on-campus and affiliated student hostel accommodation:
- General Rooms for 8 Students: UGX 350,000 per semester
- Special Rooms for 4 Students: UGX 400,000 per semester
- Special Rooms for 3 Students: UGX 450,000 per semester
- General Rooms for 2 Students: UGX 500,000 per semester
- Meals (optional board): UGX 500,000 per semester
- Inservice / Holiday teachers accommodation & meals: UGX 180,000 / KES 5,000 per session.""",
    },
    {
        "question": "What are the courses, fees, and requirements for the School of Nursing and Midwifery?",
        "category_slug": "academics",
        "source_name": "Kampala University School of Nursing & Midwifery Guide",
        "keywords": "nursing, midwifery, mutundwe, fees, entry requirements, uneb, certificate, diploma",
        "answer": """The School of Nursing & Midwifery at Mutundwe Campus offers:
1. **Certificate in Nursing / Midwifery:** Tuition UGX 2,253,500; UNEB & other payments UGX 320,000 (Nursing) / UGX 200,000 (Midwifery) per sem. Requirements: 5 passes in English, Biology, Mathematics, Chemistry, Physics at O-Level, age 18+.
2. **Diploma in Nursing / Midwifery (Direct, 3 yrs):** Tuition UGX 2,315,000; UNEB payments UGX 345,000 (Nursing) / UGX 230,000 (Midwifery) per sem. Requirements: Principal pass in Biology & subsidiary in Chemistry at A-Level.
3. **Diploma in Nursing & Midwifery (Extension/Top-up):** Hostellers UGX 2,480,000 (other UGX 330,500); Day scholars UGX 2,180,000 (other UGX 230,000). Requirements: Certificate plus 2 years experience.
4. **Bachelor of Science in Nursing:** Direct entry requires 2 Principal passes in Biology & Chemistry at A-Level; extension requires Diploma plus 2 years experience.
- Intakes: January and July.
- Contacts: Mutundwe Campus, Tel: +256 392 107 157 / +256 702 115 272, Email: nhs@ku.ac.ug.""",
    },
    {
        "question": "Does Kampala University offer programmes for inservice teachers during school holidays?",
        "category_slug": "academics",
        "source_name": "Kampala University Inservice & Holiday Programme Guide",
        "keywords": "holiday programme, inservice, teachers, may, august, december, primary education, special needs",
        "answer": """Yes. Kampala University conducts an Inservice / Holiday Programme for teachers commencing every May, August, and December school break.
Programmes & Session Tuition:
- Certificate in Early Childhood Education (ECE): UGX 150,000 / KES 5,769
- Diploma in Early Childhood Education: UGX 200,000 / KES 7,692
- Degree in Early Childhood Development: UGX 250,000 / KES 9,615
- Diploma in Primary Education: UGX 150,000 / KES 5,769
- Diploma in Secondary Education (Arts): UGX 180,000 / KES 6,923
- Diploma in Education (Sciences): UGX 200,000 / KES 7,692
- Bachelor of Arts Primary/Secondary Education: UGX 220,000 / KES 8,461
- Bachelor of Science Education: UGX 280,000 / KES 10,769
- Degree in Special Needs Education (SNE): UGX 300,000 / KES 11,538
Accommodation & meals: UGX 180,000 / KES 5,000 per session.""",
    },
    {
        "question": "Does Kampala University accept Higher Education Government Students' Loans?",
        "category_slug": "fees",
        "source_name": "Kampala University Campuses & Administration Directory",
        "keywords": "government loan, hesfb, student loan, needy students, ministry of education, financial aid",
        "answer": """Yes. Kampala University is one of the chartered private universities participating in the Higher Education Government Students' Loans Scheme administered by the Higher Education Students' Financing Board (HESFB) under the Ministry of Education and Sports to support eligible Ugandan students.""",
    },
    {
        "question": "Where are Kampala University campuses located and what are their phone numbers?",
        "category_slug": "campus",
        "source_name": "Kampala University Campuses & Administration Directory",
        "keywords": "campuses, location, contact, phone, where, ggaba, jinja, masaka, mutundwe, luweero",
        "answer": """Kampala University campuses and contact telephone numbers:
- **Main Campus (Ggaba - Kampala):** Kawuku Ggaba bypass. Tel: +256 783 655 287 / +256 393 111 294 / +256 772 450 601
- **Masaka Campus:** New Kkumbu-Kyotera-Mutukula Road. Tel: +256 772 450 601 / +256 783 655 287 / +256 393 111 294
- **Jinja Campus:** Jinja-Iganga Highway near Mailo Mbiiri. Tel: +256 783 655 287 / +256 772 450 601 / +256 434 123 549
- **School of Nursing (Mutundwe Campus):** Tel: +256 392 107 157 / +256 702 115 272 / +256 772 050 177 / +256 780 683 971
- **Graduate School (Mutundwe Kigagga Zone):** Tel: +256 392 107 157 / +256 788 464 853 / +256 783 655 287 / +256 706 484 389
- **Luweero Campus:** Tel: +256 772 450 601 / +256 783 655 287.""",
    },
    {
        "question": "What postgraduate and Master's degrees are offered at Kampala University Graduate School?",
        "category_slug": "academics",
        "source_name": "Kampala University Graduate School Directory",
        "keywords": "masters, postgraduate, graduate school, mba, pgd, msc, fees, mutundwe",
        "answer": """Kampala University Graduate School (Mutundwe Campus Kigagga Zone) offers:
- **Business & Economics:** MBA Business Admin & Mgt (UGX 1,793,000), MA HRM (UGX 1,793,000), MA Public Admin (UGX 1,793,000), MA Credit Mgt (UGX 1,900,000), MA Economic Policy / Project Planning / Economics (UGX 1,566,400).
- **Education:** MA Education Mgt (UGX 1,430,000), MSc Special Needs Ed (UGX 2,211,000), MSc Educational Psychology (UGX 3,300,000), M.Ed Language & Literature (UGX 1,650,000), PGDE (UGX 1,430,000).
- **Computing:** MSc IT / MSc Computer Science / MSc Information Science (UGX 2,024,000), PGD Computer Science & IT (UGX 2,024,000).
- **Health & Social Sciences:** MA Public Health / Health Services Research / Health Services Mgt (UGX 2,200,000), MSc Environmental Science (UGX 2,090,000), MA Peace & Conflict / SWASA / Diplomacy / Guidance & Counselling (UGX 1,900,000), MA Development Studies (UGX 1,760,000).
Contact: Tel: +256 392 107 157, Email: graduateschool@ku.ac.ug.""",
    },
]


class Command(BaseCommand):
    help = "Seed verified official Kampala University knowledge into the PostgreSQL database."

    def add_arguments(self, parser):
        parser.add_argument("--clear-demo", action="store_true", help="Remove demo knowledge records before seeding.")

    def handle(self, *args, **options):
        admin_user = User.objects.filter(is_superuser=True).first()
        today = timezone.localdate()
        valid_until = today + timedelta(days=730)  # 2 years review window

        if options["clear_demo"]:
            del_faq = FAQ.objects.filter(is_demo=True).delete()[0]
            del_art = KnowledgeArticle.objects.filter(is_demo=True).delete()[0]
            self.stdout.write(self.style.SUCCESS(f"Cleaned up {del_faq + del_art} demo records."))

        created_sources = 0
        created_articles = 0
        created_faqs = 0

        with transaction.atomic():
            # 1. Ingest Sources
            sources_map = {}
            for src_data in SOURCES_DATA:
                src, created = KnowledgeSource.objects.get_or_create(
                    name=src_data["name"],
                    department=src_data["department"],
                    defaults={
                        "reference": src_data["reference"],
                        "url": src_data["url"],
                    },
                )
                if created:
                    created_sources += 1
                sources_map[src.name] = src

            # 2. Ingest Articles
            for art_data in ARTICLES_DATA:
                category, _ = Category.objects.get_or_create(
                    slug=art_data["category_slug"],
                    defaults={"name": art_data["category_slug"].replace("-", " ").title()}
                )
                src = sources_map.get(art_data["source_name"])
                article, created = KnowledgeArticle.objects.get_or_create(
                    slug=art_data["slug"],
                    defaults={
                        "title": art_data["title"],
                        "summary": art_data["summary"],
                        "content": art_data["content"],
                        "category": category,
                        "source": src,
                        "language": "en",
                        "status": Status.PUBLISHED,
                        "verified_by": admin_user,
                        "created_by": admin_user,
                        "updated_by": admin_user,
                        "verified_date": today,
                        "effective_date": today - timedelta(days=365),
                        "review_date": valid_until,
                        "published_at": timezone.now(),
                        "is_demo": False,
                    },
                )
                if not created:
                    article.title = art_data["title"]
                    article.summary = art_data["summary"]
                    article.content = art_data["content"]
                    article.category = category
                    article.source = src
                    article.status = Status.PUBLISHED
                    article.verified_by = admin_user
                    article.verified_date = today
                    article.review_date = valid_until
                    article.is_demo = False
                    article.save()
                else:
                    created_articles += 1

            # 3. Ingest FAQs
            for faq_data in FAQS_DATA:
                category, _ = Category.objects.get_or_create(
                    slug=faq_data["category_slug"],
                    defaults={"name": faq_data["category_slug"].replace("-", " ").title()}
                )
                src = sources_map.get(faq_data["source_name"])
                faq = FAQ(
                    question=faq_data["question"],
                    answer=faq_data["answer"],
                    keywords=faq_data["keywords"],
                    priority=90,
                    category=category,
                    source=src,
                    language="en",
                    status=Status.PUBLISHED,
                    verified_by=admin_user,
                    created_by=admin_user,
                    updated_by=admin_user,
                    verified_date=today,
                    effective_date=today - timedelta(days=365),
                    review_date=valid_until,
                    published_at=timezone.now(),
                    is_demo=False,
                )
                faq.prepare()
                existing = FAQ.objects.filter(
                    language="en",
                    question_normalized=faq.question_normalized,
                ).first()
                if existing:
                    existing.question = faq_data["question"]
                    existing.answer = faq_data["answer"]
                    existing.keywords = faq_data["keywords"]
                    existing.priority = 90
                    existing.category = category
                    existing.source = src
                    existing.status = Status.PUBLISHED
                    existing.verified_by = admin_user
                    existing.verified_date = today
                    existing.review_date = valid_until
                    existing.is_demo = False
                    existing.save()
                else:
                    faq.save()
                    created_faqs += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded official Kampala University knowledge: "
                f"{created_sources} sources, {created_articles} articles, {created_faqs} FAQs."
            )
        )
