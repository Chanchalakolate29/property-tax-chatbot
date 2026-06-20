import os
import re
import requests
from django.conf import settings
from .models import Property, TaxRecord, ChatMessage, ChatConversation

# ─── Tax Calculation Constants (Simulator) ───────────────────────────────────
BASE_RATES = {
    'Zone A': 2.00,   # $ per sqft
    'Zone B': 1.50,
    'Zone C': 1.00,
}

PROPERTY_MULTIPLIERS = {
    'Residential': 1.0,
    'Commercial': 1.8,
    'Industrial': 2.2,
}

def calculate_estimated_tax(area_sqft, property_type, zone, construction_year):
    """
    Simulator Formula: Area * Base Rate * Type Multiplier * Age Factor
    Age Factor: <5 years = 1.0, 5-15 years = 0.9, >15 years = 0.8
    """
    import datetime
    current_year = datetime.datetime.now().year
    age = current_year - int(construction_year)

    if age < 5:
        age_factor = 1.0
    elif age <= 15:
        age_factor = 0.9
    else:
        age_factor = 0.8

    base_rate = BASE_RATES.get(zone, 1.00)
    multiplier = PROPERTY_MULTIPLIERS.get(property_type, 1.0)
    annual_tax = float(area_sqft) * base_rate * multiplier * age_factor
    return round(annual_tax, 2)


class ChatbotService:

    @staticmethod
    def get_context_from_db(message_text):
        """
        Scans the query for property IDs (e.g. PROP001) and fetches context from the DB.
        """
        context = ""
        matches = re.findall(r'(PROP\d+)', message_text, re.IGNORECASE)

        properties_found = []
        for prop_id in matches:
            prop_id_upper = prop_id.upper()
            try:
                prop = Property.objects.prefetch_related('tax_records', 'payments').get(property_id=prop_id_upper)
                properties_found.append(prop)
            except Property.DoesNotExist:
                continue

        if properties_found:
            context += "### DATABASE PROPERTY CONTEXT:\n"
            for prop in properties_found:
                context += f"- **Property ID**: {prop.property_id}\n"
                context += f"  - **Owner**: {prop.owner_name}\n"
                context += f"  - **Address**: {prop.address}\n"
                context += f"  - **Type**: {prop.property_type}\n"
                context += f"  - **Zone**: {prop.zone}\n"
                context += f"  - **Area**: {prop.area_sqft} sqft\n"
                context += f"  - **Construction Year**: {prop.construction_year}\n"
                context += "  - **Tax Records**:\n"
                for record in prop.tax_records.all():
                    context += f"    * Year {record.year}: Due={record.due_amount}, Total={record.tax_amount}, Status={record.status}\n"
                context += "  - **Recent Payments**:\n"
                payments = prop.payments.all()[:3]
                if payments:
                    for pay in payments:
                        context += f"    * Date {pay.payment_date.strftime('%Y-%m-%d')}: Amount Paid={pay.amount_paid}, Method={pay.payment_method}, Txn={pay.transaction_id}, Status={pay.status}\n"
                else:
                    context += "    * No payments recorded.\n"
                context += "\n"

        return context, properties_found

    @staticmethod
    def get_rule_based_response(message_text, db_context, properties, lang='en'):
        """
        Intelligent score-based intent classifier fallback with real PCMC property tax knowledge.
        Sources: housing.com, navi.com, bajajhousingfinance.in
        """
        msg = message_text.lower().strip()
        words = set(re.findall(r'\b\w+\b', msg))

        # ─── Define Intents and Keyword Scores ─────────────────────────────────
        intent_defs = [
            {
                'id': 'pcmc_areas',
                'phrases': ['which areas', 'areas under pcmc', 'pcmc area list', 'areas come under', 'what areas', 'localities under', 'zones in pcmc', 'jurisdiction of pcmc', 'pcmc boundary', 'ward list', 'list of wards', 'pcmc parts', 'which localities'],
                'keywords': ['area', 'areas', 'jurisdiction', 'zone', 'zones', 'ward', 'wards', 'region', 'regions', 'locality', 'localities', 'place', 'places', 'suburb', 'suburbs', 'covers', 'cover', 'limit', 'limits', 'wakad', 'thergaon', 'chikhali', 'bhosari', 'dapodi', 'sangvi', 'pimple', 'saudagar', 'nilakh', 'gurav', 'rahatani', 'punawale', 'ravet', 'moshi', 'nigdi', 'akurdi', 'dighi', 'bopkhel', 'phugewadi', 'kasarwadi', 'dudulgaon', 'charholi', 'tatwade', 'talawade'],
                'required': ['area', 'areas', 'jurisdiction', 'zone', 'zones', 'ward', 'wards', 'region', 'regions', 'locality', 'localities', 'suburb', 'suburbs', 'covers', 'cover', 'wakad', 'thergaon', 'chikhali', 'bhosari', 'dapodi', 'sangvi', 'pimple', 'saudagar', 'nilakh', 'gurav', 'rahatani', 'punawale', 'ravet', 'moshi', 'nigdi', 'akurdi', 'dighi', 'bopkhel', 'phugewadi', 'kasarwadi', 'dudulgaon', 'charholi', 'tatwade', 'talawade']
            },
            {
                'id': 'pcmc_info',
                'phrases': ['what is pcmc', 'about pcmc', 'pcmc stand for', 'pcmc means', 'pcmc meaning', 'history of pcmc', 'tell me about pcmc'],
                'keywords': ['pcmc', 'pimpri', 'chinchwad', 'corporation', 'municipal', 'body', 'civic'],
                'required': ['pcmc', 'pimpri', 'chinchwad', 'corporation', 'municipal']
            },
            {
                'id': 'tax_rates',
                'phrases': ['tax rates', 'rate of tax', 'tax rate', 'tax slab', 'tax slabs', 'rate list', 'how much rate', 'per sqft rate', 'charges per sqft', 'sqft rate', 'slab rates'],
                'keywords': ['rate', 'rates', 'slab', 'slabs', 'tariff', 'tariffs', 'charge', 'charges', 'percent', 'percentage', 'sqft', 'sq.ft', 'amount'],
                'required': ['rate', 'rates', 'slab', 'slabs', 'tariff', 'tariffs', 'sqft', 'sq.ft']
            },
            {
                'id': 'tax_formula',
                'phrases': ['tax formula', 'calculation formula', 'how is tax calculated', 'how to calculate tax', 'formula of tax', 'tax equation', 'calculation method', 'steps of calculation', 'calculate property tax'],
                'keywords': ['formula', 'calculate', 'calculation', 'calculated', 'equation', 'method', 'methods', 'steps', 'compute', 'computation', 'how to', 'math', 'factors', 'multiplier', 'multipliers', 'age factor', 'usage factor'],
                'required': ['formula', 'calculate', 'calculation', 'calculated', 'equation', 'method', 'methods', 'steps', 'compute', 'computation']
            },
            {
                'id': 'online_payment',
                'phrases': ['pay online', 'online payment', 'pay tax online', 'online pay', 'website to pay', 'payment portal', 'how to pay online', 'digital payment', 'net banking', 'credit card', 'upi', 'gpay', 'phonepe', 'paytm', 'qr code', 'scan and pay'],
                'keywords': ['online', 'website', 'portal', 'portals', 'link', 'links', 'internet', 'web', 'digital', 'digitally', 'netbanking', 'card', 'cards', 'upi', 'qr', 'scan', 'payzapp', 'bbps', 'gpay', 'phonepe'],
                'required': ['online', 'website', 'portal', 'link', 'links', 'internet', 'netbanking', 'upi', 'qr', 'scan', 'gpay', 'phonepe', 'card', 'cards']
            },
            {
                'id': 'offline_payment',
                'phrases': ['pay offline', 'offline payment', 'pay tax offline', 'ward office', 'in person', 'cash payment', 'pay in cash', 'cheque payment', 'pay by cheque', 'demand draft', 'pay by dd', 'tax collection centre', 'counter payment'],
                'keywords': ['offline', 'ward', 'wards', 'office', 'offices', 'cash', 'cheque', 'cheques', 'dd', 'draft', 'counter', 'counters', 'centre', 'centres', 'person', 'in-person', 'physical', 'physically'],
                'required': ['offline', 'ward', 'office', 'offices', 'cash', 'cheque', 'dd', 'draft', 'counter', 'centre', 'centres', 'person', 'in-person', 'physical']
            },
            {
                'id': 'general_payment',
                'phrases': ['how do i pay', 'where can i pay', 'how to pay', 'payment methods', 'make payment', 'pay property tax', 'payment options', 'pay my tax', 'outstanding payment', 'pay tax', 'clear tax', 'paying tax', 'how to pay pcmc', 'make a payment'],
                'keywords': ['pay', 'payment', 'payments', 'paying', 'transaction', 'transactions', 'settle', 'settling', 'clear', 'clearing', 'options', 'methods', 'where', 'how'],
                'required': ['pay', 'payment', 'payments', 'paying', 'settle', 'clear']
            },
            {
                'id': 'due_dates',
                'phrases': ['due date', 'due dates', 'last date', 'last dates', 'deadline', 'deadlines', 'when to pay', 'payment due', 'due period', 'half yearly due', 'first instalment', 'second instalment', 'due month', 'when is it due'],
                'keywords': ['due', 'date', 'dates', 'deadline', 'deadlines', 'last', 'when', 'schedule', 'instalment', 'instalments', 'half-year', 'half-yearly', 'period', 'periods', 'timeline', 'timelines'],
                'required': ['due', 'date', 'dates', 'deadline', 'deadlines', 'last', 'when', 'schedule', 'instalment', 'instalments', 'half-year', 'half-yearly', 'period', 'periods', 'timeline', 'timelines']
            },
            {
                'id': 'rebates_discounts',
                'phrases': ['tax rebate', 'tax rebates', 'tax discount', 'tax discounts', 'prompt payment', 'early bird', 'concession on tax', 'concessions', 'tax waiver', 'tax waivers', 'tax reduction', 'incentives', 'discount list', 'any discounts', 'rebates and discounts'],
                'keywords': ['rebate', 'rebates', 'discount', 'discounts', 'concession', 'concessions', 'waiver', 'waivers', 'reduction', 'reductions', 'incentive', 'incentives', 'benefit', 'benefits', 'scheme', 'schemes'],
                'required': ['rebate', 'rebates', 'discount', 'discounts', 'concession', 'concessions', 'waiver', 'waivers', 'reduction', 'reductions', 'incentive', 'incentives', 'benefit', 'benefits', 'scheme', 'schemes']
            },
            {
                'id': 'special_concessions',
                'phrases': ['for women', 'discount for women', 'women concession', 'concession for women', 'disabled discount', 'disability rebate', 'physically challenged', 'for ex-servicemen', 'ex-servicemen concession', 'freedom fighter', 'martyr families', 'ex-serviceman'],
                'keywords': ['women', 'woman', 'female', 'females', 'lady', 'ladies', 'disabled', 'disability', 'handicapped', 'challenged', 'ex-servicemen', 'ex-serviceman', 'military', 'soldier', 'soldiers', 'martyr', 'martyrs', 'widow', 'widows', 'bravery', 'medal', 'freedom', 'fighter', 'fighters'],
                'required': ['women', 'woman', 'female', 'lady', 'ladies', 'disabled', 'disability', 'handicapped', 'challenged', 'ex-servicemen', 'ex-serviceman', 'military', 'soldier', 'martyr', 'widow', 'bravery', 'freedom']
            },
            {
                'id': 'green_incentives',
                'phrases': ['green incentive', 'green incentives', 'solar discount', 'rainwater harvesting', 'solar panel', 'waste management', 'composting rebate', 'stp rebate', 'sewage treatment', 'vermiculture'],
                'keywords': ['solar', 'rainwater', 'harvesting', 'composting', 'vermicompost', 'stp', 'sewage', 'waste', 'eco-friendly', 'green', 'environment', 'sustainable', 'ecology'],
                'required': ['solar', 'rainwater', 'harvesting', 'composting', 'vermicompost', 'stp', 'sewage', 'waste', 'eco-friendly', 'green']
            },
            {
                'id': 'late_penalty',
                'phrases': ['late payment penalty', 'late fee', 'penalty interest', 'penalty rate', 'fine for late', 'late payment interest', 'consequences of late', 'missed due date', 'missed deadline', 'not pay tax on time', 'interest on delay'],
                'keywords': ['penalty', 'penalties', 'fine', 'fines', 'interest', 'late', 'default', 'defaulter', 'defaulters', 'delay', 'delayed', 'consequence', 'consequences', 'attachment', 'auction', 'unpaid'],
                'required': ['penalty', 'penalties', 'fine', 'fines', 'interest', 'late', 'default', 'defaulter', 'delay', 'delayed', 'consequence', 'attachment', 'auction']
            },
            {
                'id': 'exempt_properties',
                'phrases': ['exempted properties', 'exempt properties', 'no property tax', 'exempt from tax', 'who does not pay', 'tax free properties', 'non taxable properties', 'religious exemption', 'temple tax', 'charitable properties'],
                'keywords': ['exempt', 'exemption', 'exemptions', 'exempted', 'free', 'non-taxable', 'religious', 'temple', 'temples', 'mosque', 'mosques', 'church', 'churches', 'gurudwara', 'burial', 'cremation', 'educational', 'charitable', 'agriculture', 'agricultural', '500 sqft', '500 sq.ft', 'worship'],
                'required': ['exempt', 'exemption', 'exemptions', 'exempted', 'free', 'non-taxable', 'religious', 'temple', 'mosque', 'church', 'charitable', 'educational', 'agricultural', '500 sqft', '500 sq.ft', 'worship']
            },
            {
                'id': 'property_id_info',
                'phrases': ['property id', 'upic id', 'property number', 'find my id', 'where is property id', 'how to find upic', 'search by name', 'gat number', 'link mobile number', 'upic number', 'link property'],
                'keywords': ['id', 'upic', 'number', 'numbers', 'find', 'search', 'get', 'link', 'mobile', 'phone', 'unique', 'gat', 'division', 'divisional'],
                'required': ['id', 'upic', 'number', 'find', 'search', 'link', 'mobile', 'gat']
            },
            {
                'id': 'view_bill',
                'phrases': ['view bill', 'check bill', 'see bill', 'tax bill', 'download bill', 'get bill', 'bill copy', 'duplicate bill', 'view receipt', 'download receipt', 'get receipt', 'payment receipt', 'e-receipt', 'print receipt'],
                'keywords': ['view', 'check', 'see', 'download', 'print', 'copy', 'duplicate', 'bill', 'bills', 'receipt', 'receipts', 'invoice', 'invoices', 'e-receipt', 'e-receipts'],
                'required': ['bill', 'bills', 'receipt', 'receipts', 'invoice', 'invoices', 'e-receipt']
            },
            {
                'id': 'name_change',
                'phrases': ['name change', 'change name', 'transfer name', 'update name', 'ownership transfer', 'name correction', 'owner name change', 'change owner', 'records update'],
                'keywords': ['name', 'names', 'change', 'changes', 'transfer', 'transfers', 'update', 'updates', 'correction', 'corrections', 'ownership', 'owner', 'owners', 'sale deed'],
                'required': ['name', 'names', 'transfer', 'ownership', 'owner', 'sale deed']
            },
            {
                'id': 'support_complaint',
                'phrases': ['file complaint', 'register grievance', 'raise dispute', 'wrong tax', 'error in bill', 'sarathi helpline', 'suvidha portal', 'customer care', 'contact support', 'complaint status'],
                'keywords': ['complaint', 'complaints', 'grievance', 'grievances', 'dispute', 'disputes', 'wrong', 'error', 'errors', 'support', 'helpline', 'helplines', 'phone', 'number', 'email', 'contact', 'sarathi', 'suvidha', 'care'],
                'required': ['complaint', 'complaints', 'grievance', 'grievances', 'dispute', 'wrong', 'error', 'support', 'helpline', 'sarathi', 'suvidha']
            },
            {
                'id': 'noc_info',
                'phrases': ['get noc', 'dues clearance', 'no dues certificate', 'clearance certificate', 'no objection certificate', 'noc copy', 'download noc'],
                'keywords': ['noc', 'objection', 'clearance', 'dues', 'certificate', 'certificates', 'no-objection'],
                'required': ['noc', 'objection', 'clearance', 'dues', 'certificate']
            },
            {
                'id': 'red_zone',
                'phrases': ['red zone', 'dehu road', 'dighi magazine', 'ordnance depot', 'defence area', 'red zone waiver', 'red zone rebate', 'dighi rebate'],
                'keywords': ['red', 'zone', 'dehu', 'dighi', 'ordnance', 'depot', 'defence', 'magazine', 'waiver', 'concession', 'redzone'],
                'required': ['red', 'dehu', 'dighi', 'ordnance', 'magazine', 'redzone']
            },
            {
                'id': 'required_docs',
                'phrases': ['required documents', 'documents needed', 'papers required', 'list of documents', 'proof of ownership', 'what do i need'],
                'keywords': ['document', 'documents', 'docs', 'paper', 'papers', 'proof', 'proofs', 'identity', 'id', 'deed', 'agreement'],
                'required': ['document', 'documents', 'docs', 'paper', 'papers', 'proof', 'proofs', 'deed', 'agreement']
            },
            {
                'id': 'self_assessment',
                'phrases': ['self assessment', 'self assess', 'assess property', 'ptax_calc', 'how to assess'],
                'keywords': ['self', 'assessment', 'assess', 'ptax_calc', 'calculator', 'estimate'],
                'required': ['self', 'assessment', 'assess', 'ptax_calc']
            },
            {
                'id': 'tax_calculator',
                'phrases': ['interactive calculator', 'tax calculator', 'estimate tax', 'calculate tax for', 'live estimate', 'how to estimate'],
                'keywords': ['estimate', 'estimator', 'calculator', 'calculate', 'calculating', 'commercial', 'industrial', 'residential', 'sqft', 'zone'],
                'required': ['estimate', 'estimator', 'calculator', 'calculate', 'calculating']
            },
            {
                'id': 'greetings',
                'phrases': ['good morning', 'good afternoon', 'good evening', 'how are you'],
                'keywords': ['hi', 'hello', 'hey', 'namaste', 'greet', 'greetings', 'welcome', 'yo', 'sup'],
                'required': ['hi', 'hello', 'hey', 'namaste', 'greet', 'welcome', 'good morning', 'good afternoon', 'good evening']
            }
        ]

        # Calculate matching scores
        intent_scores = {}
        for intent in intent_defs:
            score = 0
            # 1. Phrases matching
            for phrase in intent['phrases']:
                if phrase in msg:
                    score += 10
            
            # 2. Keywords matching (whole words)
            for kw in intent['keywords']:
                if re.search(r'\b' + re.escape(kw) + r'\b', msg):
                    score += 3
            
            # 3. Required check
            if 'required' in intent:
                has_required = False
                for req in intent['required']:
                    if re.search(r'\b' + re.escape(req) + r'\b', msg):
                        has_required = True
                        break
                if not has_required:
                    score = 0

            if score > 0:
                intent_scores[intent['id']] = score

        # Determine winner
        best_intent = None
        best_score = 0
        if intent_scores:
            best_intent = max(intent_scores, key=intent_scores.get)
            best_score = intent_scores[best_intent]

        # Fallback to general query if score is too low
        if best_score < 3:
            best_intent = None

        # Build custom property context prefix if a property was detected in query
        property_prefix = ""
        if properties:
            prop = properties[0]
            unpaid_records = prop.tax_records.filter(status__in=['Unpaid', 'Partially Paid'])
            
            if best_intent in ['due_dates', 'late_penalty', 'rebates_discounts', 'online_payment', 'offline_payment', 'general_payment', None]:
                if unpaid_records:
                    total_due = sum(r.due_amount for r in unpaid_records)
                    if lang == 'mr':
                        property_prefix = f"### मालमत्ता **{prop.property_id}** (मालक: {prop.owner_name}) थकीत रक्कम स्थिती\n"
                        property_prefix += f"मला या मालमत्तेचे कर रेकॉर्ड सापडले आहेत. खालील थकीत मालमत्ता कर भरणे आवश्यक आहे:\n"
                        for r in unpaid_records:
                            property_prefix += f"- **वर्ष {r.year}**: **₹{r.due_amount}** (देय तारीख: {r.due_date})\n"
                        property_prefix += "\n*अतिरिक्त माहिती वाचण्यासाठी खाली स्क्रोल करा किंवा मालमत्ता कार्डवर Pay Now वर क्लिक करा.* \n"
                        property_prefix += f"\n[आताच भरा (Pay Now)](action:pay:{prop.property_id})\n\n---\n\n"
                    else:
                        property_prefix = f"### Property **{prop.property_id}** (Owned by {prop.owner_name}) Dues Status\n"
                        property_prefix += f"I found the tax records for this property. There are outstanding property tax payments due:\n"
                        for r in unpaid_records:
                            property_prefix += f"- **Year {r.year}**: **₹{r.due_amount}** (Due Date: {r.due_date})\n"
                        property_prefix += "\n*Scroll down to read additional info or click Pay Now on the property card.* \n"
                        property_prefix += f"\n[Pay Now](action:pay:{prop.property_id})\n\n---\n\n"
                else:
                    if lang == 'mr':
                        property_prefix = f"### मालमत्ता **{prop.property_id}** (मालक: {prop.owner_name}) स्थिती ✅\n"
                        property_prefix += "सर्व कर पूर्णपणे भरला आहे! कोणतीही थकीत रक्कम नाही.\n\n"
                        for r in prop.tax_records.all():
                            property_prefix += f"- **वर्ष {r.year}**: पूर्ण भरलेला (₹{r.tax_amount})\n"
                        property_prefix += f"\n[पावती पहा (View Receipt)](action:search:{prop.property_id})\n\n---\n\n"
                    else:
                        property_prefix = f"### Property **{prop.property_id}** (Owned by {prop.owner_name}) Status ✅\n"
                        property_prefix += "All tax dues are fully paid! No outstanding payments.\n\n"
                        for r in prop.tax_records.all():
                            property_prefix += f"- **Year {r.year}**: Fully Paid (₹{r.tax_amount})\n"
                        property_prefix += f"\n[View Receipt](action:search:{prop.property_id})\n\n---\n\n"

        # ─── Formulate Responses based on Intent ──────────────────────────────
        if best_intent == 'pcmc_areas':
            if lang == 'mr':
                resp = "### 🏛️ PCMC अधिकारांतर्गत येणारे क्षेत्र आणि परिसर\n"
                resp += "पिंपरी चिंचवड महानगरपालिका (PCMC) **१८१ चौ. किमी** क्षेत्रात पसरलेली असून तिचे **८ प्रशासकीय झोन (A–H)** आणि **३२ निवडणूक प्रभागांमध्ये** विभाजन करण्यात आले आहे.\n\n"
                resp += "**PCMC अंतर्गत येणारे मुख्य परिसर:**\n"
                resp += "- **पिंपरी आणि चिंचवड**: पिंपरी कॉलनी, चिंचवड गावठाण, काळेवाडी, पिंपरी गावठाण यांसह मुख्य भाग.\n"
                resp += "- **निगडी आणि आकुर्डी**: निगडी गावठाण, आकुर्डी गावठाण, यमुनानगर, प्राधिकरण क्षेत्र (उदा. सेक्टर २४, २५, २६, २७, २८).\n"
                resp += "- **भोसरी आणि मोशी**: भोसरी गावठाण, लांडेवाडी, मोशी गावठाण, बोरहाडे वाडी, डुडुळगाव.\n"
                resp += "- **पश्चिम उपनगरे**: वाकड, थेरगाव, पिंपळे सौदागर, पिंपळे निलख, पिंपळे गुरव, सांगवी, रहाटणी, पुनावळे, रावेत.\n"
                resp += "- **इतर प्रमुख क्षेत्रे**: चिखली, दिघी, बोपखेल, फुगेवाडी, कासारवाडी, दापोडी, चऱ्होली, तळवडे.\n\n"
                resp += "🌐 आपण अधिकृत प्रभाग नकाशे आणि झोन कार्यालये [pcmcindia.gov.in](https://www.pcmcindia.gov.in) वर पाहू शकता."
            else:
                resp = "### 🏛️ Areas & Localities under PCMC Jurisdiction\n"
                resp += "The Pimpri Chinchwad Municipal Corporation (PCMC) spans **181 sq. km** and is divided into **8 administrative zones (A–H)** and **32 electoral wards**.\n\n"
                resp += "**Major Localities Under PCMC:**\n"
                resp += "- **Pimpri & Chinchwad**: Core regions including Pimpri Colony, Chinchwad Gaothan, Kalewadi, Pimpri Gaothan.\n"
                resp += "- **Nigdi & Akurdi**: Nigdi Gaothan, Akurdi Gaothan, Yamunanagar, Pradhikaran Sectors (e.g. Sectors 24, 25, 26, 27, 28).\n"
                resp += "- **Bhosari & Moshi**: Bhosari Gaothan, Landewadi, Moshi Gaothan, Borhade Wadi, Dudulgaon.\n"
                resp += "- **Western Suburbs**: Wakad, Thergaon, Pimple Saudagar, Pimple Nilakh, Pimple Gurav, Sangvi, Rahatani, Punawale, Ravet.\n"
                resp += "- **Other Notable Areas**: Chikhali, Dighi, Bopkhel, Phugewadi, Kasarwadi, Dapodi, Charholi, Talawade.\n\n"
                resp += "🌐 You can view the official ward maps and zone offices on [pcmcindia.gov.in](https://www.pcmcindia.gov.in)."
            return property_prefix + resp

        elif best_intent == 'pcmc_info':
            if lang == 'mr':
                resp = "### 🏛️ पिंपरी चिंचवड महानगरपालिका (PCMC) बद्दल माहिती\n"
                resp += "**PCMC** ही पिंपरी, चिंचवड, आकुर्डी, निगडी आणि उत्तर-पश्चिम पुण्याच्या औद्योगिक आणि निवासी हबचे नियंत्रण करणारी नागरी संस्था आहे.\n\n"
                resp += "**मुख्य ठळक वैशिष्ट्ये:**\n"
                resp += "- **स्थापना**: १९८२.\n"
                resp += "- **डिजिटल गव्हर्नन्समध्ये आघाडीवर**: डिजिटल मालमत्ता कर संकलन लागू करणाऱ्या पहिल्या भारतीय महानगरपालिकांपैकी एक.\n"
                resp += "- **रचना**: ३२ प्रभागांचे व्यवस्थापन करणाऱ्या ४ निवडणूक कार्यालयांसह **८ क्षेत्र/झोन (A–H)** चे प्रशासन करते.\n"
                resp += "- **कर दर**: झोन आणि श्रेणीनुसार अधिकृत PCMC कर दर **₹१७.१८ ते ₹३१.४४ प्रति चौ.फूट** दरम्यान आहेत.\n\n"
                resp += "🌐 अधिकृत पोर्टल: [pcmcindia.gov.in](https://www.pcmcindia.gov.in)"
            else:
                resp = "### 🏛️ About Pimpri Chinchwad Municipal Corporation (PCMC)\n"
                resp += "**PCMC** is the civic body governing the industrial and residential hub of Pimpri, Chinchwad, Akurdi, Nigdi, and north-western Pune.\n\n"
                resp += "**Key Highlights:**\n"
                resp += "- **Established**: 1982.\n"
                resp += "- **First in Digital Governance**: One of the first Indian municipal bodies to implement digital property tax collection.\n"
                resp += "- **Structure**: Administers **8 regions/zones (A–H)** with 4 electoral offices managing 32 wards.\n"
                resp += "- **Tax rates**: Standard PCMC tax rates range from **₹17.18 to ₹31.44 per sqft** depending on zone and category.\n\n"
                resp += "🌐 Official Portal: [pcmcindia.gov.in](https://www.pcmcindia.gov.in)"
            return property_prefix + resp

        elif best_intent == 'tax_rates':
            if lang == 'mr':
                resp = "### 💰 PCMC मालमत्ता कर दर\n"
                resp += "परिसर झोन (झोन A–H) आणि मालमत्ता वापर श्रेणीवर आधारित PCMC मालमत्ता कर दर **₹१७.१८ ते ₹३१.४४ प्रति चौ.फूट** दरम्यान आहेत.\n\n"
                resp += "**PCMC मालमत्ता कराचे सूत्र:**\n"
                resp += "`मालमत्ता कर = बांधकाम क्षेत्रफळ (चौ.मी.) × बेस युनिट दर × मालमत्ता प्रकार दर × वय घटक × वापर घटक`\n\n"
                resp += "| घटक | वर्णन |\n"
                resp += "|---|---|\n"
                resp += "| **स्थान झोन** | प्रशासकीय झोन (A–H) बेस युनिट दर ठरवतात. |\n"
                resp += "| **मालमत्ता प्रकार** | निवासी (सर्वात कमी गुणाकार) < व्यावसायिक < औद्योगिक (सर्वात जास्त गुणाकार). |\n"
                resp += "| **इमारतीचे वय** | जुन्या बांधकामांना घसारा सवलत मिळते. |\n"
                resp += "| **वास्तविक वापर** | स्वतः राहणाऱ्या निवासी मालमत्तांना भाड्याने दिलेल्या मालमत्तांच्या तुलनेत सवलत मिळते. |\n\n"
                resp += "📊 अधिकृत दरांची मोजणी करा: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
            else:
                resp = "### 💰 PCMC Property Tax Rates\n"
                resp += "PCMC property tax rates range between **₹17.18 and ₹31.44 per sq.ft.** based on the locality zone (Zones A–H) and property usage category.\n\n"
                resp += "**Formula for PCMC Property Tax:**\n"
                resp += "`Property Tax = Built-up Area (sqm) × Base Unit Rate × Property Type Rate × Age Factor × Usage Factor`\n\n"
                resp += "| Factor | Description |\n"
                resp += "|---|---|\n"
                resp += "| **Location Zone** | Administrative zones (A–H) define the base unit rate. |\n"
                resp += "| **Property Type** | Residential (lowest multiplier) < Commercial < Industrial (highest multiplier). |\n"
                resp += "| **Age of Building** | Older constructions receive depreciation concessions. |\n"
                resp += "| **Actual Usage** | Self-occupied residential properties get rebates compared to rented properties. |\n\n"
                resp += "📊 Calculate official rates: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
            return property_prefix + resp

        elif best_intent == 'tax_formula':
            if lang == 'mr':
                resp = "### 🧮 PCMC मालमत्ता कर मोजणी सूत्र\n"
                resp += "अधिकृत महानगरपालिका कर आकारणीसाठी, सूत्र खालीलप्रमाणे आहे:\n"
                resp += "`वार्षिक कर = बांधकाम क्षेत्रफळ × बेस युनिट दर × वापर गुणाकार × वय घटक × श्रेणी घटक`\n\n"
                resp += "**सिम्युलेटर सूत्र (या डॅशबोर्डवर वापरलेले):**\n"
                resp += "`अंदाजे कर = क्षेत्रफळ (चौ.फूट) × झोन बेस दर × मालमत्ता प्रकार गुणाकार × वय घसारा घटक`\n\n"
                resp += "**सिम्युलेटर गुणाकार घटक:**\n"
                resp += "1. **बेस दर (Base Rates)**:\n"
                resp += "   - **झोन A**: ₹२.०० / चौ.फूट\n"
                resp += "   - **झोन B**: ₹१.५० / चौ.फूट\n"
                resp += "   - **झोन C**: ₹१.०० / चौ.फूट\n"
                resp += "2. **मालमत्ता गुणाकार (Property Multipliers)**:\n"
                resp += "   - **निवासी (Residential)**: १.०x\n"
                resp += "   - **व्यावसायिक (Commercial)**: १.८x\n"
                resp += "   - **औद्योगिक (Industrial)**: २.२x\n"
                resp += "3. **वय घसारा घटक (Age Depreciation Factor)**:\n"
                resp += "   - **५ वर्षांपेक्षा कमी जुनी**: १.०x\n"
                resp += "   - **५ ते १५ वर्षे जुनी**: ०.९x\n"
                resp += "   - **१५ वर्षांपेक्षा जास्त जुनी**: ०.८x\n\n"
                resp += "💡 परस्परसंवादी (interactive) मोजणीसाठी, डाव्या बाजूला असलेल्या **कर मोजणी** टॅबवर जा!"
            else:
                resp = "### 🧮 PCMC Property Tax Calculation Formula\n"
                resp += "For official municipal tax assessments, the formula is:\n"
                resp += "`Annual Tax = Built-up Area × Base Unit Rate × Usage Multiplier × Age Factor × Category Factor`\n\n"
                resp += "**Simulator Formula (Used on this Dashboard):**\n"
                resp += "`Estimated Tax = Area (sqft) × Zone Base Rate × Property Type Multiplier × Age Depreciation Factor`\n\n"
                resp += "**Simulator Multipliers:**\n"
                resp += "1. **Base Rates**:\n"
                resp += "   - **Zone A**: ₹2.00 / sqft\n"
                resp += "   - **Zone B**: ₹1.50 / sqft\n"
                resp += "   - **Zone C**: ₹1.00 / sqft\n"
                resp += "2. **Property Multipliers**:\n"
                resp += "   - **Residential**: 1.0x\n"
                resp += "   - **Commercial**: 1.8x\n"
                resp += "   - **Industrial**: 2.2x\n"
                resp += "3. **Age Depreciation Factor**:\n"
                resp += "   - **< 5 years old**: 1.0x\n"
                resp += "   - **5 - 15 years old**: 0.9x\n"
                resp += "   - **> 15 years old**: 0.8x\n\n"
                resp += "💡 For an interactive calculation, switch to the **Tax Calculator** tab on the left!"
            return property_prefix + resp

        elif best_intent == 'online_payment':
            if lang == 'mr':
                resp = "### 💻 PCMC मालमत्ता कर ऑनलाईन कसा भरावा\n"
                resp += "तुमचा मालमत्ता कर ऑनलाईन भरण्यासाठी या सोप्या पायऱ्या फॉलो करा:\n\n"
                resp += "1. **अधिकृत पोर्टलला भेट द्या**: 🔗 [ptaxservices.pcmcindia.gov.in/onlinepayment](https://ptaxservices.pcmcindia.gov.in/onlinepayment) वर जा.\n"
                resp += "2. **तुमची मालमत्ता शोधा**: UPIC ID, मोबाईल नंबर किंवा विभाग / गट / मालमत्ता क्रमांक वापरून शोधा.\n"
                resp += "3. **देय रक्कम तपासा**: तुमच्या थकीत कराच्या बिलाचे पुनरावलोकन करा. `Total Amount to Pay (Amount with Concession-Fajil Amount)` अंतर्गत दर्शविलेली रक्कम हीच प्रत्यक्षात देय रक्कम आहे.\n"
                resp += "4. **पेमेंट पर्याय निवडा**: क्रेडिट कार्ड, डेबिट कार्ड, नेट बँकिंग किंवा UPI द्वारे सुरक्षितपणे पे करा.\n"
                resp += "5. **पावती डाउनलोड करा**: पुरावा म्हणून तयार झालेली **ई-पावती (e-receipt) PDF** जतन करा.\n\n"
                resp += "⚠️ **व्यवहार प्रलंबित (Pending) आहे का?** पैसे वजा झाले परंतु पावती लगेच तयार झाली नाही, तर स्थिती अपडेट होण्यासाठी **३ कामकाजाचे दिवस** वाट पहा."
            else:
                resp = "### 💻 How to Pay PCMC Property Tax Online\n"
                resp += "Follow these simple steps to pay your property tax online:\n\n"
                resp += "1. **Visit official portal**: Go to 🔗 [ptaxservices.pcmcindia.gov.in/onlinepayment](https://ptaxservices.pcmcindia.gov.in/onlinepayment)\n"
                resp += "2. **Search your property**: Search using UPIC ID, mobile number, or Division / Group / Property Number.\n"
                resp += "3. **Verify Dues**: Review your outstanding tax bill. The amount listed under `Total Amount to Pay (Amount with Concession-Fajil Amount)` is the actual payable amount.\n"
                resp += "4. **Choose Payment Gateway**: Pay securely via Credit Card, Debit Card, Net Banking, or UPI.\n"
                resp += "5. **Download Receipt**: Keep the generated **e-receipt PDF** as proof.\n\n"
                resp += "⚠️ **Transaction Pending?** If money is debited but receipt isn't generated immediately, wait for **3 working days** for the status to update."
            return property_prefix + resp

        elif best_intent == 'offline_payment':
            if lang == 'mr':
                resp = "### 🏢 PCMC मालमत्ता कर ऑफलाईन कसा भरावा\n"
                resp += "आपण ऑफलाईन पेमेंट करू इच्छित असल्यास, आपण कोणत्याही नियुक्त केलेल्या **PCMC नागरी सुविधा केंद्र (CFC)** किंवा प्रभाग कार्यालयात भरू शकता:\n\n"
                resp += "1. **कार्यालय शोधा**: जवळच्या PCMC प्रभाग कार्यालयाला (झोन A–H) भेट द्या.\n"
                resp += "2. **आवश्यक तपशील**: तुमचा युनिक **मालमत्ता आयडी / UPIC ID** किंवा पूर्वीचे कराचे बिल द्या.\n"
                resp += "3. **पेमेंट पद्धती**: **रोख (Cash), धनादेश (Cheque), डिमांड ड्राफ्ट (DD), क्रेडिट/डेबिट कार्ड किंवा UPI** स्वीकारले जाते.\n"
                resp += "4. **पावती**: पेमेंट केल्यावर लगेचच शिक्का मारलेली प्रत्यक्ष पोचपावती मिळवा.\n\n"
                resp += "*टीप: डिमांड ड्राफ्ट/धनादेश 'The Commissioner, Pimpri Chinchwad Municipal Corporation' च्या नावाने काढावा.*"
            else:
                resp = "### 🏢 How to Pay PCMC Property Tax Offline\n"
                resp += "If you prefer offline payment, you can pay at any designated **PCMC citizen facilitation centre (CFC)** or ward office:\n\n"
                resp += "1. **Locate Office**: Visit the nearest PCMC Ward Office (Zones A–H).\n"
                resp += "2. **Details Needed**: Provide your unique **Property ID / UPIC ID** or previous tax bill.\n"
                resp += "3. **Payment Methods**: Accepts **Cash, Cheque, Demand Draft (DD), Credit/Debit Cards, or UPI**.\n"
                resp += "4. **Receipt**: Obtain a stamped physical acknowledgement receipt immediately upon payment.\n\n"
                resp += "*Note: Demand Drafts/Cheques should be drawn in favor of 'The Commissioner, Pimpri Chinchwad Municipal Corporation'.*"
            return property_prefix + resp

        elif best_intent == 'general_payment':
            if lang == 'mr':
                resp = "### 💳 तुमचा PCMC मालमत्ता कर कसा भरावा\n"
                resp += "आपला मालमत्ता कर भरण्यासाठी दोन सोयीस्कर पद्धती उपलब्ध आहेत:\n\n"
                resp += "**🌐 ऑनलाईन (शिफारस केलेले):**\n"
                resp += "1. पोर्टलला भेट द्या: [ptaxservices.pcmcindia.gov.in/onlinepayment](https://ptaxservices.pcmcindia.gov.in/onlinepayment)\n"
                resp += "2. मालमत्ता आयडी किंवा नोंदणीकृत मोबाईल क्रमांकाद्वारे शोधा.\n"
                resp += "3. UPI, कार्ड किंवा नेट बँकिंग वापरून व्यवहार पूर्ण करा आणि PDF पावती डाउनलोड करा.\n\n"
                resp += "**🏢 ऑफलाईन:**\n"
                resp += "कोणत्याही PCMC प्रभाग कार्यालयाला किंवा CFC काउंटरला भेट द्या. रोख, धनादेश, डीडी किंवा UPI द्वारे भरा.\n\n"
                resp += "🎁 **सवलत सूचना**: **३० जून** पूर्वी कर भरून **५% ते १०% त्वरित पेमेंट सवलत** मिळवा!"
            else:
                resp = "### 💳 How to Pay Your PCMC Property Tax\n"
                resp += "You have two convenient methods to settle your PCMC property tax:\n\n"
                resp += "**🌐 Online (Recommended):**\n"
                resp += "1. Visit the portal: [ptaxservices.pcmcindia.gov.in/onlinepayment](https://ptaxservices.pcmcindia.gov.in/onlinepayment)\n"
                resp += "2. Search by Property ID or registered mobile number.\n"
                resp += "3. Complete transaction using UPI, Card, or Net Banking and download the PDF receipt.\n\n"
                resp += "**🏢 Offline:**\n"
                resp += "Visit any PCMC Ward Office or CFC counter. Pay via Cash, Cheque, DD, or UPI.\n\n"
                resp += "🎁 **Rebate Alert**: Pay before **June 30** to claim a **5% to 10% prompt payment discount**!"
            return property_prefix + resp

        elif best_intent == 'due_dates':
            if lang == 'mr':
                resp = "### 📅 PCMC मालमत्ता कर देय तारखा\n"
                resp += "PCMC मधील मालमत्ता कर **दोन सहामाही हप्त्यांमध्ये** देय असतो:\n\n"
                resp += "| हप्ता | आकारणी कालावधी | पेमेंट देय तारीख |\n"
                resp += "|---|---|---|\n"
                resp += "| **१ ला हप्ता** | १ एप्रिल – ३० सप्टेंबर | **३० जून** (३१ मे वरून मुदत वाढवली) |\n"
                resp += "| **२ रा हप्ता** | १ ऑक्टोबर – ३१ मार्च | **३१ डिसेंबर** |\n\n"
                resp += "⚠️ **उशिरा भरल्यास दंड**: या मुदती चुकवल्यास थकीत रकमेवर **२% प्रति महिना** दराने दंड आकारला जातो.\n"
                resp += "🎁 **सवलतीची संधी**: सामान्य करावर **१०% पर्यंत लवकर कर भरणा (early bird) सवलत** मिळवण्यासाठी ३० जूनपूर्वी तुमचा पूर्ण वार्षिक कर भरा!"
            else:
                resp = "### 📅 PCMC Property Tax Due Dates\n"
                resp += "Property tax in PCMC is payable in **two half-yearly instalments**:\n\n"
                resp += "| Instalment | Assessment Period | Payment Due Date |\n"
                resp += "|---|---|---|\n"
                resp += "| **1st Instalment** | April 1 – September 30 | **June 30** (Extended from May 31) |\n"
                resp += "| **2nd Instalment** | October 1 – March 31 | **December 31** |\n\n"
                resp += "⚠️ **Penalty for Delay**: Missing these deadlines incurs a penalty of **2% per month** on the outstanding dues.\n"
                resp += "🎁 **Rebate Opportunity**: Pay your full annual tax by **June 30** to claim up to a **10% early bird rebate** on the general tax!"
            return property_prefix + resp

        elif best_intent == 'rebates_discounts':
            if lang == 'mr':
                resp = "### 🎁 PCMC मालमत्ता कर सवलत आणि सूट\n"
                resp += "त्वरित पेमेंट आणि पर्यावरणपूरक उपायांना प्रोत्साहन देण्यासाठी PCMC **सामान्य कर (General Tax)** घटकावर अनेक सवलती देते:\n\n"
                resp += "- **त्वरित भरणा / ऑनलाईन पेमेंट सवलत**:\n"
                resp += "  - वार्षिक कर ₹२५,००० पर्यंत असल्यास आणि ३० जूनपूर्वी पूर्ण भरल्यास सामान्य करावर **१०% सवलत**.\n"
                resp += "  - वार्षिक कर ₹२५,००० पेक्षा जास्त असल्यास आणि ३० जूनपूर्वी पूर्ण भरल्यास सामान्य करावर **५% सवलत**.\n"
                resp += "- **सलग भरणा सवलत**: सलग ३ वर्षे वेळेवर कर भरल्यास चौथ्या वर्षी अतिरिक्त **२% सवलत** मिळते.\n"
                resp += "- **पर्यावरणपूरक / हरित सवलत**: सौर पॅनेल, रेन वॉटर हार्वेस्टिंग, किंवा वर्मीकंपोस्टिंग/खत निर्मिती प्रकल्प उभारणाऱ्या निवासी मालमत्तांसाठी **५% ते १०% सवलत**.\n\n"
                resp += "हरित सवलतीसाठी अर्ज कसा करावा: [ptaxservices.pcmcindia.gov.in/CitizenLogin](https://ptaxservices.pcmcindia.gov.in/CitizenLogin) वर लॉग इन करा आणि कार्यरत यंत्रणेच्या फोटोंसह सवलत विनंती सबमिट करा."
            else:
                resp = "### 🎁 PCMC Property Tax Rebates & Discounts\n"
                resp += "PCMC offers several concessions on the **General Tax** component to incentivize prompt payments and eco-friendly measures:\n\n"
                resp += "- **Prompt Payment / Online Payment Rebates**:\n"
                resp += "  - **10% rebate** on general tax if annual tax is up to ₹25,000 and paid in full by June 30.\n"
                resp += "  - **5% rebate** on general tax if annual tax is above ₹25,000 and paid in full by June 30.\n"
                resp += "- **Consecutive Payment Rebate**: An extra **2% rebate** on the 4th year if payments were made on-time for 3 consecutive years.\n"
                resp += "- **Eco-Friendly / Green Rebate**: **5% to 10% concession** for residential properties installing Solar Panels, Rainwater Harvesting, or Vermiculture/Composting systems.\n\n"
                resp += "How to apply for green rebates: Log in to [ptaxservices.pcmcindia.gov.in/CitizenLogin](https://ptaxservices.pcmcindia.gov.in/CitizenLogin) and submit the concession request with active system photos."
            return property_prefix + resp

        elif best_intent == 'special_concessions':
            if lang == 'mr':
                resp = "### 🎖️ PCMC श्रेणी-आधारित सवलती\n"
                resp += "PCMC मालमत्ता मालकांच्या विशिष्ट गटांसाठी सामान्य करात लक्षणीय सवलती प्रदान करते:\n\n"
                resp += "- **महिला मालमत्ता धारक**: **केवळ** महिलेच्या नावावर नोंदणीकृत असलेल्या निवासी मालमत्तांना सामान्य करावर **३०% सवलत** मिळते.\n"
                resp += "- **दिव्यांग मालमत्ता धारक**: ४०% पेक्षा जास्त अपंगत्व असलेल्या व्यक्तींच्या नावावर नोंदणीकृत मालमत्तांना सामान्य करावर **५०% सवलत** मिळते.\n"
                resp += "- **माजी सैनिक आणि हुतात्मा कुटुंबे**: संरक्षण कर्मचारी, माजी सैनिक, शौर्य पदक विजेते आणि हुतात्म्यांच्या विधवांना त्यांच्या निवासी मालमत्तेवर **१००% पर्यंत मालमत्ता कर माफी** मिळते.\n"
                resp += "- **स्वातंत्र्य सैनिक**: नोंदणीकृत स्वातंत्र्य सैनिकांना सामान्य करात **१००% माफी** मिळते.\n\n"
                resp += "📄 *टीप: सवलतीचे अर्ज आणि पात्रतेचा पुरावा प्रभाग कार्यालयात किंवा ऑनलाईन सिटीझन पोर्टलवर सादर करणे आवश्यक आहे.*"
            else:
                resp = "### 🎖️ PCMC Category-Based Concessions\n"
                resp += "PCMC provides significant general tax waivers for specific groups of property owners:\n\n"
                resp += "- **Women Property Owners**: Residential properties registered **exclusively** in the name of a woman get a **30% rebate** on general tax.\n"
                resp += "- **Differently Abled Owners**: Properties registered in the name of persons with >40% disability receive a **50% rebate** on general tax.\n"
                resp += "- **Ex-Servicemen & Martyrs**: Defense personnel, ex-servicemen, bravery medal winners, and widows of martyrs receive up to a **100% property tax waiver** on their residential property.\n"
                resp += "- **Freedom Fighters**: Registered freedom fighters get a **100% waiver** on general tax.\n\n"
                resp += "📄 *Note: Concession requests and proof of eligibility must be submitted at the ward office or online citizen portal.*"
            return property_prefix + resp

        elif best_intent == 'green_incentives':
            if lang == 'mr':
                resp = "### 🌿 PCMC मधील पर्यावरणपूरक / हरित सवलती\n"
                resp += "आपल्या जागेत पर्यावरणपूरक यंत्रणा कार्यान्वित करण्यासाठी सामान्य मालमत्ता करात सूट मिळवा:\n\n"
                resp += "- **केवळ कार्यरत STP (सांडपाणी प्रक्रिया प्रकल्प)**: सामान्य करावर **३% सवलत**.\n"
                resp += "- **जागेवरच कंपोस्टिंग / गांडूळ खत निर्मिती**: सामान्य करावर **५% सवलत**.\n"
                resp += "- **रेन वॉटर हार्वेस्टिंग प्रणाली**: सामान्य करावर **५% सवलत**.\n"
                resp += "- **सौर ऊर्जा निर्मिती प्रणाली**: सामान्य करावर **५% सवलत**.\n"
                resp += "- **कंपोस्टिंग आणि STP एकत्रित**: सामान्य करावर **८% सवलत**.\n"
                resp += "- **शून्य कचरा (Zero Waste) प्रणाली आणि STP**: सामान्य करावर **१०% सवलत**.\n\n"
                resp += "पुराव्याचे फोटो आणि अर्जासह [सिटीझन पोर्टल](https://ptaxservices.pcmcindia.gov.in/CitizenLogin) वर अर्ज सादर करा."
            else:
                resp = "### 🌿 Eco-friendly / Green Concessions in PCMC\n"
                resp += "Get a discount on your general property tax for implementing eco-friendly installations on your premises:\n\n"
                resp += "- **Operational STP (Sewage Treatment Plant) only**: **3% rebate** on general tax.\n"
                resp += "- **On-site Composting / Vermiculture**: **5% rebate** on general tax.\n"
                resp += "- **Rainwater Harvesting system**: **5% rebate** on general tax.\n"
                resp += "- **Solar power generation system**: **5% rebate** on general tax.\n"
                resp += "- **Composting & STP together**: **8% rebate** on general tax.\n"
                resp += "- **Zero Waste system & STP**: **10% rebate** on general tax.\n\n"
                resp += "Submit application along with proof photos at the [Citizen Portal](https://ptaxservices.pcmcindia.gov.in/CitizenLogin)."
            return property_prefix + resp

        elif best_intent == 'late_penalty':
            if lang == 'mr':
                resp = "### ⚠️ उशिरा पेमेंट केल्यास दंड आणि परिणाम\n"
                resp += "PCMC च्या नियमांनुसार थकीत मालमत्ता कर भरल्यास गंभीर परिणाम होऊ शकतात:\n\n"
                resp += "- **२% प्रति महिना व्याज**: मुदतीनंतर दर महिन्याच्या पहिल्या दिवशी थकीत रकमेत जोडले जाते.\n"
                resp += "- **एकत्रित व्याज**: न भरल्यास वर्षाला **२४% पर्यंत व्याज**.\n"
                resp += "- **कायदेशीर नोटीस आणि जप्ती**: PCMC कडे वॉरंट नोटीस जारी करणे, बँक खाती गोठवणे आणि मालमत्ता जप्त (सीझ) करण्याचा अधिकार आहे.\n"
                resp += "- **मालमत्तेचा लिलाव**: थकबाकी न भरल्यास थकबाकी वसुलीसाठी मालमत्तेचा जाहीर लिलाव केला जाऊ शकतो.\n\n"
                resp += "**दंड टाळण्यासाठी महत्त्वाच्या मुदती:**\n"
                resp += "- पहिले सहामाही: **३० जून**\n"
                resp += "- दुसरे सहामाही: **३१ डिसेंबर**"
            else:
                resp = "### ⚠️ Late Payment Penalty & Consequences\n"
                resp += "Delayed property tax payments attract severe consequences under PCMC rules:\n\n"
                resp += "- **2% Interest per month**: Added to outstanding amount on the first day of every month post-deadline.\n"
                resp += "- **Accumulated Interest**: Up to **24% per year** if unpaid.\n"
                resp += "- **Legal Notice & Attachment**: PCMC reserves the right to issue warrant notices, freeze bank accounts, and attach (seize) properties.\n"
                resp += "- **Property Auction**: Unresolved defaults will lead to the public auction of the property to recover dues.\n\n"
                resp += "**Deadlines to avoid penalty:**\n"
                resp += "- 1st Half Year: **June 30**\n"
                resp += "- 2nd Half Year: **December 31**"
            return property_prefix + resp

        elif best_intent == 'exempt_properties':
            if lang == 'mr':
                resp = "### 🚫 PCMC मालमत्ता करातून सूट मिळालेल्या मालमत्ता\n"
                resp += "खालील प्रकारच्या मालमत्तांना महानगरपालिका करातून **पूर्णपणे सूट** देण्यात आली आहे:\n\n"
                resp += "- 🕌 **धार्मिक स्थळे**: मंदिरे, मशिदी, चर्च, गुरुद्वार आणि धार्मिक विश्वस्त संस्था.\n"
                resp += "- ⚰️ **स्मशानभूमी आणि दफनभूमी**: सार्वजनिक दफन भूमी.\n"
                resp += "- 🎓 **शैक्षणिक आणि धर्मादाय संस्था**: शासन अनुदानित शाळा, महाविद्यालये आणि नोंदणीकृत धर्मादाय संस्था.\n"
                resp += "- 🏠 **५०० चौ. फुटांपेक्षा कमी निवासी घरे**: लहान घरांना सामान्य कर घटकातून सूट आहे.\n"
                resp += "- 🌾 **कृषी जमीन**: शेतीसाठी सक्रियपणे वापरली जाणारी जमीन (बिगरशेती रिक्त भूखंड करपात्र आहेत)."
            else:
                resp = "### 🚫 Properties Exempted from PCMC Property Tax\n"
                resp += "The following classes of properties are **fully exempt** from municipal tax:\n\n"
                resp += "- 🕌 **Places of Worship**: Temples, mosques, churches, gurudwaras, and religious trusts.\n"
                resp += "- ⚰️ **Cemeteries & Crematoriums**: Public burial grounds.\n"
                resp += "- 🎓 **Educational & Charitable Institutions**: Government-aided schools, colleges, and registered charities.\n"
                resp += "- 🏠 **Residential Units Under 500 sq.ft.**: Tiny homes are exempt from the general tax component.\n"
                resp += "- 🌾 **Agricultural Land**: Land actively used for farming (though non-agricultural vacant land is taxable)."
            return property_prefix + resp

        elif best_intent == 'property_id_info':
            if lang == 'mr':
                resp = "### 🔑 तुमचा PCMC मालमत्ता आयडी / UPIC ID कसा शोधावा\n"
                resp += "तुमचा **मालमत्ता आयडी (UPIC)** हा एक १० अंकी अनन्य (unique) ओळख कोड आहे.\n\n"
                resp += "**शोधण्याचे मार्ग:**\n"
                resp += "1. कोणतीही **जुनी मालमत्ता कराची पावती** किंवा मनपा बिल तपासा.\n"
                resp += "2. वेब पोर्टलवर शोधा: [publicptaxpcmc.in](https://publicptaxpcmc.in/) ला भेट द्या आणि प्रभाग, झोन, मालकाचे नाव किंवा पत्त्यानुसार शोधा.\n"
                resp += "3. तुमच्या स्थानिक **प्रभाग कार्यालयाला** भेट द्या.\n\n"
                resp += "**मालमत्ता आयडीला मोबाईल क्रमांक लिंक करा:**\n"
                resp += "[publicptax.pcmcindia.gov.in](https://publicptax.pcmcindia.gov.in/) वर जा -> **'Link property with mobile number'** निवडा -> झोन, ग्रुप आणि प्रॉपर्टी आयडी प्रविष्ट करा."
            else:
                resp = "### 🔑 How to Find Your PCMC Property ID / UPIC ID\n"
                resp += "Your **Property ID (UPIC)** is a unique 10-digit identification code.\n\n"
                resp += "**Ways to find it:**\n"
                resp += "1. Check any **old physical tax receipt** or municipal bill.\n"
                resp += "2. Search on the web portal: Visit [publicptaxpcmc.in](https://publicptaxpcmc.in/) and search by division, zone, owner name, or address.\n"
                resp += "3. Visit your local **Ward Office**.\n\n"
                resp += "**Link Mobile Number to Property ID:**\n"
                resp += "Visit [publicptax.pcmcindia.gov.in](https://publicptax.pcmcindia.gov.in/) -> select **'Link property with mobile number'** -> Enter Zone, Group, and Property ID."
            return property_prefix + resp

        elif best_intent == 'view_bill':
            if lang == 'mr':
                resp = "### 📋 PCMC मालमत्ता कर बिल आणि पावत्या पहा किंवा डाउनलोड करा\n"
                resp += "तुमचे चालू कर बिल पाहण्यासाठी किंवा डुप्लिकेट पेमेंट पावती डाउनलोड करण्यासाठी:\n\n"
                resp += "**कर बिल पहा आणि डाउनलोड करा:**\n"
                resp += "1. [publicptaxpcmc.in](https://publicptaxpcmc.in/) ला भेट द्या.\n"
                resp += "2. झोन क्र., ग्रुप क्र., आणि मालमत्ता क्र. प्रविष्ट करा किंवा नावाने शोधा.\n"
                resp += "3. **Show** वर क्लिक करा -> **View Bill** निवडा -> PDF म्हणून डाउनलोड करा.\n\n"
                resp += "**ई-पावती (E-Receipt) डाउनलोड करा:**\n"
                resp += "1. [ptaxservices.pcmcindia.gov.in](https://ptaxservices.pcmcindia.gov.in/) वर लॉगिन करा.\n"
                resp += "2. **Payment History** वर जा -> **Transaction ID** वर क्लिक करा -> **Download PDF Receipt** वर क्लिक करा."
            else:
                resp = "### 📋 View or Download PCMC Property Tax Bill & Receipts\n"
                resp += "To view your active tax statement or download duplicate payment receipts:\n\n"
                resp += "**View & Download Tax Bill:**\n"
                resp += "1. Visit [publicptaxpcmc.in](https://publicptaxpcmc.in/).\n"
                resp += "2. Enter Zone No., Group No., and Property No. or search by name.\n"
                resp += "3. Click **Show** -> select **View Bill** -> Download as PDF.\n\n"
                resp += "**Download E-Receipt:**\n"
                resp += "1. Log in to [ptaxservices.pcmcindia.gov.in](https://ptaxservices.pcmcindia.gov.in/).\n"
                resp += "2. Go to **Payment History** -> Click **Transaction ID** -> Click **Download PDF Receipt**."
            return property_prefix + resp

        elif best_intent == 'name_change':
            if lang == 'mr':
                resp = "### 📝 PCMC कर रेकॉर्डमध्ये नाव बदलणे (मालमत्ता हस्तांतरण)\n"
                resp += "मालमत्ता कर रेकॉर्डमध्ये मालकी हक्क हस्तांतरित करण्यासाठी किंवा नाव दुरुस्त करण्यासाठी:\n\n"
                resp += "**आवश्यक कागदपत्रे:**\n"
                resp += "1. साक्षांकित (attested) **नोंदणीकृत विक्री करार (Sale Deed) / गिफ्ट डीडची** प्रत.\n"
                resp += "2. अद्ययावत **भरलेली मालमत्ता कराची पावती**.\n"
                resp += "3. गृहनिर्माण संस्थेकडून (Housing Society) **न हरकत प्रमाणपत्र (NOC)**.\n"
                resp += "4. भरलेला **अर्ज क्रमांक १ (Application Form No. 1)**.\n"
                resp += "5. इमारत पूर्णत्व प्रमाणपत्राची (Completion Certificate) प्रत.\n\n"
                resp += "**प्रक्रिया**: आपल्या स्थानिक PCMC प्रभाग कार्यालयातील महसूल आयुक्तांकडे कागदपत्रे सादर करा. सामान्यतः **मालमत्ता मूल्याच्या ०.५%** हस्तांतरण शुल्क आकारले जाते. नाव अपडेट होण्यासाठी **१५-२० कामकाजाचे दिवस** लागतात."
            else:
                resp = "### 📝 Name Change in PCMC Tax Records (Property Transfer)\n"
                resp += "To transfer ownership or correct a name in property tax records:\n\n"
                resp += "**Required Documents:**\n"
                resp += "1. Attested copy of the **registered Sale Deed / Gift Deed**.\n"
                resp += "2. Latest **paid property tax receipt**.\n"
                resp += "3. **No Objection Certificate (NOC)** from the housing society.\n"
                resp += "4. Completed **Application Form No. 1**.\n"
                resp += "5. Copy of building completion certificate.\n\n"
                resp += "**Process**: Submit documents to the Revenue Commissioner at your local PCMC ward office. A transfer fee of **0.5% of the property value** is typically charged. Name updates take **15–20 working days**."
            return property_prefix + resp

        elif best_intent == 'support_complaint':
            if lang == 'mr':
                resp = "### 📞 PCMC मदत आणि तक्रारी\n"
                resp += "बिलातील वाद, चुकीची मालमत्ता माहिती किंवा पेमेंट अपयशासाठी PCMC शी संपर्क साधा:\n\n"
                resp += "- **सारथी हेल्पलाइन (सामान्य नागरी सहाय्य)**: 📞 **८८८८००६६६६**\n"
                resp += "- **मालमत्ता कर टोल-फ्री हेल्पलाइन**: 📞 **१८००-८३३-२७००** (सोम–शुक्र, सकाळी १० ते संध्याकाळी ६)\n"
                resp += "- **अधिकृत तक्रार निवारण पोर्टल**: 🌐 [PCMC Grievance Redressal](http://103.224.247.131:8085/Grievance/citizen/)\n"
                resp += "- **ईमेल सपोर्ट**: 📧 **ptax.survey@pcmcindia.gov.in**"
            else:
                resp = "### 📞 PCMC Support & Grievances\n"
                resp += "For billing disputes, incorrect property details, or payment failures, contact PCMC:\n\n"
                resp += "- **Sarathi Helpline (General Civic Support)**: 📞 **8888006666**\n"
                resp += "- **Property Tax Toll-Free Helpline**: 📞 **1800-833-2700** (Mon–Fri, 10 AM to 6 PM)\n"
                resp += "- **Official Grievance Portal**: 🌐 [PCMC Grievance Redressal](http://103.224.247.131:8085/Grievance/citizen/)\n"
                resp += "- **Email Support**: 📧 **ptax.survey@pcmcindia.gov.in**"
            return property_prefix + resp

        elif best_intent == 'noc_info':
            if lang == 'mr':
                resp = "### 📄 PCMC मालमत्ता कर NOC (थकबाकी नसलेले प्रमाणपत्र)\n"
                resp += "मालमत्ता विक्री करताना, गृहकर्जासाठी अर्ज करताना किंवा मालकी हस्तांतरित करताना मालमत्ता कर NOC आवश्यक असते.\n\n"
                resp += "**NOC मिळवण्याची पद्धत:**\n"
                resp += "1. सुनिश्चित करा की सर्व मालमत्ता कराची थकबाकी पूर्णपणे भरली आहे (थकीत शिल्लक = ₹०.००).\n"
                resp += "2. [publicptaxpcmc.in](https://publicptaxpcmc.in/) वर जा.\n"
                resp += "3. **NOC Certificate** वर क्लिक करा -> मालमत्ता आयडी प्रविष्ट करा -> तपशील तपासा.\n"
                resp += "4. **Generate NOC** वर क्लिक करा आणि डिजिटली स्वाक्षरी केलेली PDF डाउनलोड करा."
            else:
                resp = "### 📄 PCMC Property Tax NOC (No Dues Certificate)\n"
                resp += "A Property Tax NOC is essential when selling a property, applying for a home loan, or transferring titles.\n\n"
                resp += "**How to obtain NOC:**\n"
                resp += "1. Ensure all property tax dues are fully paid (Outstanding balance = ₹0.00).\n"
                resp += "2. Go to [publicptaxpcmc.in](https://publicptaxpcmc.in/).\n"
                resp += "3. Click on **NOC Certificate** -> enter Property ID -> verify details.\n"
                resp += "4. Click **Generate NOC** and download the digitally signed PDF."
            return property_prefix + resp

        elif best_intent == 'red_zone':
            if lang == 'mr':
                resp = "### 🔴 PCMC रेड झोन सवलत\n"
                resp += "PCMC मधील नियुक्त \"रेड झोन\" (लष्करी बफर झोन) मध्ये असलेल्या मालमत्तांसाठी:\n\n"
                resp += "- **रेड झोन क्षेत्रे**: देहू रोड ऑर्डनन्स डेपो (२०००-यार्ड बफर) आणि दिघी मॅगझिन डेपो (११४५-यार्ड बफर) — निगडी, भोसरी, चिखली, तळवडे, चऱ्होली या भागांना प्रभावित करतात.\n"
                resp += "- **५०% मालमत्ता कर माफी**: PCMC या बफर झोनमधील निवासी आणि व्यावसायिक मालमत्तांसाठी सामान्य करात ५०% माफी देते.\n"
                resp += "- **अट**: सर्व थकबाकी पूर्णपणे भरलेली असावी."
            else:
                resp = "### 🔴 PCMC Red Zone Concession\n"
                resp += "For properties situated in the designated \"Red Zones\" (military buffer zones) of PCMC:\n\n"
                resp += "- **Red Zone Areas**: Dehu Road Ordnance Depot (2000-yard buffer) and Dighi Magazine Depot (1145-yard buffer) — affecting parts of Nigdi, Bhosari, Chikhali, Talawade, Charholi.\n"
                resp += "- **50% Property Tax Waiver**: PCMC grants a 50% waiver on general tax for residential and commercial properties in these buffer zones.\n"
                resp += "- **Condition**: All outstanding dues must be fully cleared."
            return property_prefix + resp

        elif best_intent == 'required_docs':
            if lang == 'mr':
                resp = "### 📁 PCMC कर आकारणीसाठी आवश्यक कागदपत्रे\n"
                resp += "नवीन मालमत्तेची नोंदणी करताना किंवा कर दराबाबत आक्षेप घेताना आपल्याला खालील कागदपत्रांची आवश्यकता असेल:\n"
                resp += "1. **मालकीचा पुरावा**: नोंदणीकृत खरेदी खत (Sale Deed), हस्तांतरण दस्तऐवज (Conveyance Deed) किंवा इंडेक्स-२ (Index-II).\n"
                resp += "2. **ओळखपत्र**: आधार कार्ड, पॅन कार्ड किंवा मतदार ओळखपत्र.\n"
                resp += "3. **मालमत्ता तपशील**: मंजूर इमारत आराखडा (Approved Plan), इमारत पूर्णत्व प्रमाणपत्र (Completion Certificate) आणि चटई क्षेत्र मोजमाप.\n"
                resp += "4. **मागील पावत्या**: पूर्वी भरलेल्या कराच्या पावत्या (लागू असल्यास)."
            else:
                resp = "### 📁 Required Documents for PCMC Tax Assessments\n"
                resp += "When registering a new property or disputing tax rates, you will need:\n"
                resp += "1. **Proof of Ownership**: Registered Sale Deed, Conveyance Deed, or Index-II.\n"
                resp += "2. **Identification**: Aadhaar Card, PAN Card, or Voter ID.\n"
                resp += "3. **Property Details**: Approved building plan, completion certificate, and area measurements.\n"
                resp += "4. **Previous Receipts**: Old tax paid receipts (if applicable)."
            return property_prefix + resp

        elif best_intent == 'self_assessment':
            if lang == 'mr':
                resp = "### 🧮 PCMC मालमत्ता कर स्व-मूल्यांकन (Self-Assessment)\n"
                resp += "नवीन बांधलेल्या मालमत्तेचे स्वतः मूल्यांकन करण्यासाठी:\n"
                resp += "1. या लिंकवर जा: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html).\n"
                resp += "2. तपशील भरा: झोन, बांधकामाचा प्रकार, मालमत्ता वापर (निवासी/व्यावसायिक) आणि चटई क्षेत्र.\n"
                resp += "3. स्व-मूल्यांकित वार्षिक कराची गणना करण्यासाठी सबमिट करा.\n"
                resp += "4. PCMC मूल्यांकन अधिकाऱ्याकडे सबमिट करण्यासाठी ऑनलाईन घोषणापत्र (Declaration Form) पूर्ण करा."
            else:
                resp = "### 🧮 PCMC Property Tax Self-Assessment\n"
                resp += "To self-assess a newly constructed property:\n"
                resp += "1. Go to: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html).\n"
                resp += "2. Fill details: Zone, construction type, property usage (residential/commercial), and built-up area.\n"
                resp += "3. Submit to calculate the self-assessed annual tax.\n"
                resp += "4. Complete the online declaration form to submit to the PCMC assessor."
            return property_prefix + resp

        elif best_intent == 'tax_calculator':
            # Run simulation extraction
            area_match = (
                re.search(r'(\d+)\s*sq', msg) or
                re.search(r'area\s*(?:of|is)?\s*(\d+)', msg) or
                re.search(r'\b(\d{3,5})\b', msg)
            )
            zone = 'Zone A'
            if 'zone b' in msg:
                zone = 'Zone B'
            elif 'zone c' in msg:
                zone = 'Zone C'

            prop_type = 'Residential'
            if 'commercial' in msg:
                prop_type = 'Commercial'
            elif 'industrial' in msg:
                prop_type = 'Industrial'

            built_year = 2020
            year_match = re.search(r'\b(19\d\d|20\d\d)\b', msg)
            if year_match:
                built_year = int(year_match.group(1))

            if area_match:
                area = float(area_match.group(1))
                estimated_tax = calculate_estimated_tax(area, prop_type, zone, built_year)
                if lang == 'mr':
                    mr_type = "निवासी (Residential)" if prop_type == 'Residential' else ("व्यावसायिक (Commercial)" if prop_type == 'Commercial' else "औद्योगिक (Industrial)")
                    resp = "### 🧮 थेट कराचा अंदाज (Live Tax Estimate)\n"
                    resp += "आपण दिलेल्या निकषांवर आधारित:\n\n"
                    resp += f"- **मालमत्तेचे क्षेत्रफळ**: {area} चौ.फूट\n"
                    resp += f"- **श्रेणी**: {mr_type} (गुणाकार घटक: {PROPERTY_MULTIPLIERS[prop_type]}x)\n"
                    resp += f"- **झोन**: {zone} (बेस दर: ₹{BASE_RATES[zone]:.2f}/चौ.फूट)\n"
                    resp += f"- **बांधकाम वर्ष**: {built_year}\n\n"
                    resp += f"### **अंदाजे वार्षिक कर: ₹{estimated_tax:,.2f}**\n\n"
                    resp += "*सूत्र:* `क्षेत्रफळ × बेस दर × श्रेणी गुणाकार × वय घटक`\n\n"
                    resp += "💡 अधिकृत PCMC दरांसाठी (₹१७.१८–₹३१.४४/चौ.फूट): [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
                else:
                    resp = "### 🧮 Live Tax Estimate\n"
                    resp += "Based on the parameters you provided:\n\n"
                    resp += f"- **Property Size**: {area} sqft\n"
                    resp += f"- **Category**: {prop_type} (multiplier: {PROPERTY_MULTIPLIERS[prop_type]}x)\n"
                    resp += f"- **Zone**: {zone} (base rate: ₹{BASE_RATES[zone]:.2f}/sqft)\n"
                    resp += f"- **Year Built**: {built_year}\n\n"
                    resp += f"### **Estimated Annual Tax: ₹{estimated_tax:,.2f}**\n\n"
                    resp += "*Formula:* `Area × Base Rate × Category Multiplier × Age Factor`\n\n"
                    resp += "💡 For official PCMC rates (₹17.18–₹31.44/sqft): [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
                return property_prefix + resp
            else:
                if lang == 'mr':
                    resp = "### 🧮 कर मोजणी मदत\n"
                    resp += "मी आपल्या मालमत्ता कराचा अंदाज लावू शकतो! कृपया खालील माहिती द्या:\n"
                    resp += "1. **क्षेत्रफळ** चौरस फुटात (उदा., 1500 sqft)\n"
                    resp += "2. **मालमत्तेचा प्रकार** (Residential, Commercial, किंवा Industrial)\n"
                    resp += "3. **झोन** (Zone A, Zone B, किंवा Zone C)\n"
                    resp += "4. **बांधकामाचे वर्ष** (उदा., 2015)\n\n"
                    resp += "किंवा परस्परसंवादी अंदाजासाठी डाव्या बाजूला असलेल्या **कर मोजणी** टॅबचा वापर करा!\n\n"
                    resp += "📊 अधिकृत PCMC स्व-मूल्यांकन: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
                else:
                    resp = "### 🧮 Tax Calculator Assistance\n"
                    resp += "I can estimate your property tax! Please provide:\n"
                    resp += "1. **Area** in square feet (e.g., 1500 sqft)\n"
                    resp += "2. **Property Type** (Residential, Commercial, or Industrial)\n"
                    resp += "3. **Zone** (Zone A, Zone B, or Zone C)\n"
                    resp += "4. **Year of Construction** (e.g., 2015)\n\n"
                    resp += "Or use the **Tax Calculator** tab for an interactive estimate!\n\n"
                    resp += "📊 Official PCMC Self-Assessment: [pcmcindia.gov.in/ptax_calc](https://www.pcmcindia.gov.in/ptax_calc/index.html)"
                return property_prefix + resp

        elif best_intent == 'greetings':
            if lang == 'mr':
                resp = "### 🤖 करसुलभ एआय — PCMC मालमत्ता कर सहाय्यकामध्ये आपले स्वागत आहे!\n"
                resp += "नमस्कार! मी **पिंपरी चिंचवड महानगरपालिका (PCMC)** मालमत्ता करासाठी आपला एआय सहाय्यक आहे. मी आपल्याला खालील गोष्टींमध्ये मदत करू शकतो:\n\n"
                resp += "- 🔍 **मालमत्ता रेकॉर्ड तपासा**: झटपट माहितीसाठी `PROP001` टाईप करा\n"
                resp += "- 🧮 **कर मोजणी**: '1500 sqft commercial Zone B 2018'\n"
                resp += "- 💳 **पेमेंट मार्गदर्शिका**: 'How do I pay PCMC property tax online?'\n"
                resp += "- 📅 **देय तारखा**: 'What is the last date for PCMC property tax?'\n"
                resp += "- 🎁 **सवलती/सूट**: 'What rebates are available on PCMC tax?'\n"
                resp += "- ⚠️ **दंड (Penalties)**: 'What is the penalty for late payment?'\n"
                resp += "- 🏛️ **PCMC बद्दल**: 'What is PCMC?'\n"
                resp += "- 📞 **संपर्क**: 'How do I contact PCMC for property tax help?'\n\n"
                resp += "मी आज आपल्याला कशी मदत करू शकतो?"
            else:
                resp = "### 🤖 Welcome to TaxEase AI — PCMC Property Tax Assistant!\n"
                resp += "Hello! I'm your AI assistant for **Pimpri Chinchwad Municipal Corporation (PCMC)** property tax. Here's what I can help you with:\n\n"
                resp += "- 🔍 **Check Tax Records**: Type `PROP001` for instant details\n"
                resp += "- 🧮 **Calculate Tax**: '1500 sqft commercial Zone B 2018'\n"
                resp += "- 💳 **Payment Guide**: 'How do I pay PCMC property tax online?'\n"
                resp += "- 📅 **Due Dates**: 'What is the last date for PCMC property tax?'\n"
                resp += "- 🎁 **Discounts**: 'What rebates are available on PCMC tax?'\n"
                resp += "- ⚠️ **Penalties**: 'What is the penalty for late payment?'\n"
                resp += "- 🏛️ **About PCMC**: 'What is PCMC?'\n"
                resp += "- 📞 **Contact**: 'How do I contact PCMC for property tax help?'\n\n"
                resp += "How can I assist you today?"
            return resp

        # ─── Default Fallback ─────────────────────────────────────────────────
        if properties:
            # If property detected, but no matching intent, return property details
            prop = properties[0]
            if lang == 'mr':
                resp = f"### **{prop.property_id}** साठी मालमत्ता रेकॉर्ड\n"
                resp += f"मालक: **{prop.owner_name}** | पत्ता: *{prop.address}*\n\n"
                resp += f"- **प्रकार**: {prop.property_type} | **झोन**: {prop.zone}\n"
                resp += f"- **क्षेत्र**: {prop.area_sqft} sqft | **बांधकाम वर्ष**: {prop.construction_year}\n\n"
                resp += "आपण या मालमत्तेसाठी 'tax dues' (कर थकबाकी), 'payment history' (पेमेंट इतिहास), किंवा 'calculate tax' (कर मोजणी) याबद्दल विचारू शकता."
            else:
                resp = f"### Property record for **{prop.property_id}**\n"
                resp += f"Owner: **{prop.owner_name}** | Address: *{prop.address}*\n\n"
                resp += f"- **Type**: {prop.property_type} | **Zone**: {prop.zone}\n"
                resp += f"- **Area**: {prop.area_sqft} sqft | **Built**: {prop.construction_year}\n\n"
                resp += "You can ask about 'tax dues', 'payment history', or 'calculate tax' for this property."
            return property_prefix + resp

        if lang == 'mr':
            resp = "### 🏛️ PCMC मालमत्ता कर सहाय्यक\n"
            resp += f"तुमच्या चौकशीबद्दल धन्यवाद: \"*{message_text}*\"\n\n"
            resp += "मी PCMC (पिंपरी चिंचवड महानगरपालिका) मालमत्ता कराशी संबंधित खालील बाबींमध्ये मदत करू शकतो:\n"
            resp += "- 🔍 **मालमत्ता रेकॉर्ड** — **PROP001** सारखा मालमत्ता आयडी प्रविष्ट करा\n"
            resp += "- 🧮 **कर मोजणी** — कराचा अंदाज घेण्यासाठी किंवा सूत्राबद्दल विचारा\n"
            resp += "- 💳 **ऑनलाईन पेमेंट** — [pcmcindia.gov.in](https://www.pcmcindia.gov.in)\n"
            resp += "- 📅 **देय तारखा** — ३० जून (१ ला हप्ता) | ३१ डिसेंबर (२ रा हप्ता)\n"
            resp += "- 🎁 **कर सवलती** — ५% ते १०% त्वरित पेमेंट, ३०% महिला मालक, ५०% दिव्यांग, १००% माजी सैनिक\n"
            resp += "- ⚠️ **उशिरा भरल्यास दंड** — २% प्रति महिना\n"
            resp += "- 📞 **हेल्पलाइन** — १८००-८३३-२७००\n\n"
            resp += "कृपया तुमची चौकशी स्पष्ट करा किंवा सुरू करण्यासाठी मालमत्ता आयडी प्रविष्ट करा."
        else:
            resp = "### 🏛️ PCMC Property Tax Assistant\n"
            resp += f"Thank you for your query: \"*{message_text}*\"\n\n"
            resp += "I can assist with PCMC (Pimpri Chinchwad Municipal Corporation) property tax:\n"
            resp += "- 🔍 **Property records** — Type a Property ID like **PROP001**\n"
            resp += "- 🧮 **Tax calculation** — Ask to estimate or explain the formula\n"
            resp += "- 💳 **Online payment** — [pcmcindia.gov.in](https://www.pcmcindia.gov.in)\n"
            resp += "- 📅 **Due dates** — June 30 (1st instalment) | December 31 (2nd instalment)\n"
            resp += "- 🎁 **Rebates** — 5% to 10% prompt payment, 30% women, 50% disabled, 100% ex-servicemen\n"
            resp += "- ⚠️ **Late penalty** — 2% per month\n"
            resp += "- 📞 **Helpline** — 1800-833-2700\n\n"
            resp += "Could you refine your query or type a Property ID to get started?"
        return resp

    @classmethod
    def get_chatbot_response(cls, conversation, message_text, lang='en', state=None):
        """
        Main entry point. Fetches DB context, calls Gemini if API key is set,
        otherwise falls back to rule-based parser. Saves messages to DB.
        """
        if state is None:
            state = {}

        # ─── Multi-turn Slot Filling for Tax Calculator ───
        if state.get('estimating'):
            step = state.get('step', 1)
            msg_lower = message_text.lower().strip()
            
            if msg_lower in ['cancel', 'stop', 'quit', 'रद्द करा']:
                bot_text = "Tax estimation cancelled." if lang != 'mr' else "कर मोजणी रद्द केली."
                ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                return bot_text, {}
                
            if step == 1:
                try:
                    area = float(re.sub(r'[^\d.]', '', msg_lower))
                    if area <= 0: raise ValueError
                    state['area'] = area
                    state['step'] = 2
                    if lang == 'mr':
                        bot_text = f"उत्तम. क्षेत्रफळ {area} चौ.फूट आहे. मालमत्तेचा प्रकार कोणता आहे?\n\n[निवासी (Residential)](action:chat:Residential) [व्यावसायिक (Commercial)](action:chat:Commercial) [औद्योगिक (Industrial)](action:chat:Industrial)"
                    else:
                        bot_text = f"Great. Area is {area} sqft. What is the property type?\n\n[Residential](action:chat:Residential) [Commercial](action:chat:Commercial) [Industrial](action:chat:Industrial)"
                except:
                    bot_text = "Please enter a valid number for the area in sqft." if lang != 'mr' else "कृपया चौरस फुटांमध्ये क्षेत्रफळासाठी वैध संख्या प्रविष्ट करा."
                
                ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                return bot_text, state
                
            elif step == 2:
                if 'residential' in msg_lower or 'निवासी' in msg_lower:
                    state['type'] = 'Residential'
                elif 'commercial' in msg_lower or 'व्यावसायिक' in msg_lower:
                    state['type'] = 'Commercial'
                elif 'industrial' in msg_lower or 'औद्योगिक' in msg_lower:
                    state['type'] = 'Industrial'
                else:
                    bot_text = "Please select a valid property type: Residential, Commercial, or Industrial." if lang != 'mr' else "कृपया वैध मालमत्ता प्रकार निवडा: निवासी, व्यावसायिक किंवा औद्योगिक."
                    ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                    ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                    return bot_text, state

                state['step'] = 3
                if lang == 'mr':
                    bot_text = f"ठीक आहे, {state['type']}. आता, मालमत्ता कोणत्या झोनमध्ये आहे?\n\n[झोन A](action:chat:Zone A) [झोन B](action:chat:Zone B) [झोन C](action:chat:Zone C)"
                else:
                    bot_text = f"Got it, {state['type']}. Now, which Zone is the property in?\n\n[Zone A](action:chat:Zone A) [Zone B](action:chat:Zone B) [Zone C](action:chat:Zone C)"
                
                ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                return bot_text, state
                
            elif step == 3:
                if 'a' in msg_lower or 'ए' in msg_lower:
                    state['zone'] = 'Zone A'
                elif 'b' in msg_lower or 'बी' in msg_lower:
                    state['zone'] = 'Zone B'
                elif 'c' in msg_lower or 'सी' in msg_lower:
                    state['zone'] = 'Zone C'
                else:
                    bot_text = "Please select a valid zone (A, B, or C)." if lang != 'mr' else "कृपया वैध झोन निवडा (A, B, किंवा C)."
                    ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                    ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                    return bot_text, state

                state['step'] = 4
                bot_text = "Almost done. In which year was the property constructed (e.g., 2015)?" if lang != 'mr' else "जवळपास पूर्ण झाले. मालमत्तेचे बांधकाम कोणत्या वर्षी झाले (उदा., 2015)?"
                ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                return bot_text, state
                
            elif step == 4:
                try:
                    year = int(re.sub(r'[^\d]', '', msg_lower))
                    if year < 1800 or year > 2030: raise ValueError
                    state['year'] = year
                except:
                    bot_text = "Please enter a valid 4-digit year (e.g., 2015)." if lang != 'mr' else "कृपया वैध 4-अंकी वर्ष प्रविष्ट करा (उदा., 2015)."
                    ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                    ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                    return bot_text, state
                    
                est = calculate_estimated_tax(state['area'], state['type'], state['zone'], state['year'])
                
                if lang == 'mr':
                    bot_text = f"### 🧮 कर मोजणी पूर्ण!\n- **क्षेत्रफळ**: {state['area']} sqft\n- **प्रकार**: {state['type']}\n- **झोन**: {state['zone']}\n- **वर्ष**: {state['year']}\n\n### **अंदाजे वार्षिक कर: ₹{est:,.2f}**\n\n[मुख्य मेनू (Main Menu)](action:chat:Hi)"
                else:
                    bot_text = f"### 🧮 Tax Calculation Complete!\n- **Area**: {state['area']} sqft\n- **Type**: {state['type']}\n- **Zone**: {state['zone']}\n- **Year**: {state['year']}\n\n### **Estimated Annual Tax: ₹{est:,.2f}**\n\n[Main Menu](action:chat:Hi)"
                
                ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
                ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
                return bot_text, {}

        # If user explicitly asks to calculate tax, initiate slot filling
        if not state.get('estimating') and any(kw in message_text.lower() for kw in ['calculate tax', 'estimate tax', 'tax calculator', 'कर मोजणी', 'कर मोजा']):
            state['estimating'] = True
            state['step'] = 1
            bot_text = "I can help you estimate your property tax. First, what is the built-up area in square feet?" if lang != 'mr' else "मी तुम्हाला तुमचा मालमत्ता कर मोजण्यासाठी मदत करू शकतो. प्रथम, चौरस फुटांमध्ये बांधकाम क्षेत्रफळ किती आहे?"
            ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)
            ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
            return bot_text, state

        # 1. Save user message
        ChatMessage.objects.create(conversation=conversation, sender='User', message=message_text)

        # 2. Get DB context
        db_context, properties = cls.get_context_from_db(message_text)

        # 3. Try Gemini, fallback to rules
        api_key = os.getenv('GEMINI_API_KEY')

        if api_key:
            try:
                recent_messages = list(reversed(
                    ChatMessage.objects.filter(conversation=conversation).order_by('-timestamp')[:10]
                ))

                system_instruction = (
                    "You are a professional AI assistant for the Pimpri Chinchwad Municipal Corporation (PCMC), India. "
                    "Help citizens with PCMC property tax inquiries. "
                    "Key PCMC facts:\n"
                    "- Covers: Pimpri, Chinchwad, Akurdi, Nigdi, Bhosari, north-western Pune.\n"
                    "- Tax rates: ₹17.18–₹31.44 per sqft. Half-yearly: May 31 & December 31.\n"
                    "- Formula: Area × Base Rate × Type Rate × Age Factor × Usage Factor.\n"
                    "- Late penalty: 2%/month (up to 24%/year).\n"
                    "- Online payment: ptaxservices.pcmcindia.gov.in/onlinepayment\n"
                    "- Rebates: 5% early payment, 50% ex-servicemen, 40% disabled, 50% Red Zone (FY26-27).\n"
                    "- Exemptions: Religious places, burial grounds, charity/education, <500 sqft residential.\n"
                    "- Helpline: 1800-833-2700 | Email: ptax.survey@pcmcindia.gov.in\n"
                    "- Property ID: unique 10-digit number. Find at publicptaxpcmc.in.\n"
                    "- Simulator in this portal uses: Zone A=₹2.00, Zone B=₹1.50, Zone C=₹1.00/sqft; "
                    "Residential=1.0x, Commercial=1.8x, Industrial=2.2x; Age factor <5y=1.0, 5-15y=0.9, >15y=0.8\n\n"
                    "If DB context has property info, use it for specific answers. "
                    "Always use Markdown formatting. Be concise and helpful."
                )

                if lang == 'mr':
                    system_instruction += "\n\nIMPORTANT: You MUST write your entire response in Marathi language. Use clear, formal Marathi terms for property tax concepts, but keep property codes (e.g. PROP001) in English format so they match database search patterns."

                contents = []
                combined_user_text = f"{db_context}\n" if db_context else ""

                for msg_obj in recent_messages[:-1]:
                    role = "user" if msg_obj.sender == 'User' else "model"
                    contents.append({"role": role, "parts": [{"text": msg_obj.message}]})

                combined_user_text += f"User message: {message_text}"
                contents.append({"role": "user", "parts": [{"text": combined_user_text}]})

                payload = {
                    "contents": contents,
                    "systemInstruction": {"parts": [{"text": system_instruction}]},
                    "generationConfig": {"temperature": 0.3, "maxOutputTokens": 800}
                }
                headers = {"Content-Type": "application/json"}

                # Try models in order: newest first
                GEMINI_MODELS = [
                    "gemini-2.0-flash",
                    "gemini-1.5-flash",
                    "gemini-1.5-flash-latest",
                    "gemini-pro",
                ]
                bot_text = None
                for model_name in GEMINI_MODELS:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
                    response = requests.post(url, headers=headers, json=payload, timeout=10)
                    if response.status_code == 200:
                        bot_text = response.json()['candidates'][0]['content']['parts'][0]['text']
                        break  # success — stop trying

                if bot_text is None:
                    bot_text = cls.get_rule_based_response(message_text, db_context, properties, lang=lang)

            except Exception as e:
                bot_text = cls.get_rule_based_response(message_text, db_context, properties, lang=lang)
                offline_banner = "*(ऑफलाईन मोड — कनेक्शन एरर)*\n\n" if lang == 'mr' else "*(Offline mode — connection error)*\n\n"
                bot_text = offline_banner + bot_text
        else:
            bot_text = cls.get_rule_based_response(message_text, db_context, properties, lang=lang)
            offline_note = "\n\n*ऑफलाईन मोड — संपूर्ण चॅट एआयसाठी `.env` मध्ये `GEMINI_API_KEY` जोडा.*" if lang == 'mr' else "\n\n*Offline mode — Add `GEMINI_API_KEY` to `.env` for full conversational AI.*"
            bot_text += offline_note

        # 4. Save bot response
        ChatMessage.objects.create(conversation=conversation, sender='Bot', message=bot_text)
        return bot_text, state
