import { useMemo, useState } from "react";
import {
  Download,
  Eye,
  EyeOff,
  X,
  Search,
  Database,
  Brain,
  CheckCircle,
  Filter,
  Activity
} from "lucide-react";
import * as XLSX from "xlsx";
import "./style.css";

const API_URL = "http://localhost:8000/api/leads/generate";
const RUN_STORAGE_KEY = "adspace_lead_runs";
const LEAD_DB_STORAGE_KEY = "adspace_lead_local_db";

const INDUSTRY_OPTIONS = [
  "Retail",
  "FMCG",
  "Automobile",
  "Real Estate",
  "Healthcare",
  "Education",
  "FinTech",
  "Travel & Hospitality",
  "Consumer Electronics",
  "Insurance"
];

const DATABASE_OPTIONS = ["Apollo.io"];

const GPT_MODELS = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1", "gpt-4o"];

const GLOBAL_REGIONS = [
  "United States",
  "Canada",
  "United Kingdom",
  "Germany",
  "France",
  "UAE",
  "Saudi Arabia",
  "India",
  "Bengaluru",
  "Mumbai",
  "Delhi NCR",
  "Hyderabad",
  "Chennai",
  "Pune",
  "Singapore",
  "Japan",
  "South Korea",
  "Australia",
  "Brazil",
  "Mexico"
];

function App() {
  const [page, setPage] = useState("home");

  const [databaseProvider, setDatabaseProvider] = useState("Apollo.io");
  const [gptModel, setGptModel] = useState("gpt-4o-mini");
  const [region, setRegion] = useState("United States");
  const [leadCount, setLeadCount] = useState(5);
  const [maxContacts, setMaxContacts] = useState(6);
  const [minRevenue, setMinRevenue] = useState(0);
  const [minEmployees, setMinEmployees] = useState(0);
  const [brandedRequired, setBrandedRequired] = useState(true);
  const [marketPresenceRequired, setMarketPresenceRequired] = useState(true);
  const [industries, setIndustries] = useState(["Retail"]);
  const [campaignGoal, setCampaignGoal] = useState(
    "Find branded organizations likely to spend on digital ad campaigns based on market presence, revenue, employee strength, and regional expansion."
  );

  const [runStatus, setRunStatus] = useState("Not Started");

  const [runs, setRuns] = useState(() => {
    try {
      const savedRuns = localStorage.getItem(RUN_STORAGE_KEY);
      return savedRuns ? JSON.parse(savedRuns) : [];
    } catch {
      return [];
    }
  });

  const [localLeadDb, setLocalLeadDb] = useState(() => {
    try {
      const savedDb = localStorage.getItem(LEAD_DB_STORAGE_KEY);
      return savedDb ? JSON.parse(savedDb) : [];
    } catch {
      return [];
    }
  });

  const [selectedRun, setSelectedRun] = useState("");
  const [leads, setLeads] = useState([]);
  const [selectedRows, setSelectedRows] = useState({});
  const [approvedRows, setApprovedRows] = useState({});
  const [rejectedRows, setRejectedRows] = useState({});
  const [activeLead, setActiveLead] = useState(null);

  const [enrichModalOpen, setEnrichModalOpen] = useState(false);
  const [contactModalOpen, setContactModalOpen] = useState(false);
  const [visibleContacts, setVisibleContacts] = useState({});
  const [selectedContacts, setSelectedContacts] = useState({});

  const saveRun = (newRun) => {
    setRuns((prevRuns) => {
      const updatedRuns = [newRun, ...prevRuns].slice(0, 25);
      localStorage.setItem(RUN_STORAGE_KEY, JSON.stringify(updatedRuns));
      return updatedRuns;
    });
  };

  const saveToLocalLeadDb = (runId, newLeads, payload, rawResponse) => {
    const records = newLeads.map((lead, index) => ({
      db_id: `LEAD-${Date.now()}-${index}`,
      run_id: runId,
      created_at: new Date().toISOString(),
      source: databaseProvider,
      payload,
      raw_lead: lead,
      raw_response_available: !!rawResponse
    }));

    setLocalLeadDb((prevDb) => {
      const updatedDb = [...records, ...prevDb];
      localStorage.setItem(LEAD_DB_STORAGE_KEY, JSON.stringify(updatedDb));
      return updatedDb;
    });
  };

  const clearRuns = () => {
    localStorage.removeItem(RUN_STORAGE_KEY);
    localStorage.removeItem(LEAD_DB_STORAGE_KEY);
    setRuns([]);
    setLocalLeadDb([]);
    setSelectedRun("");
    resetLeadState();
    setRunStatus("Not Started");
  };

  const toggleIndustry = (industry) => {
    if (industries.includes(industry)) {
      setIndustries(industries.filter((item) => item !== industry));
    } else {
      setIndustries([...industries, industry]);
    }
  };

  const normalizeDatabaseProvider = (provider) => {
    if (provider === "Apollo.io") return "apollo";
    return provider.toLowerCase();
  };

  const resetLeadState = () => {
    setLeads([]);
    setApprovedRows({});
    setRejectedRows({});
    setSelectedRows({});
    setActiveLead(null);
    setSelectedContacts({});
    setVisibleContacts({});
    setEnrichModalOpen(false);
    setContactModalOpen(false);
  };

  const getContactFullName = (contact) => {
    const fullName =
      contact?.name ||
      contact?.full_name ||
      contact?.person_name ||
      `${contact?.first_name || ""} ${contact?.last_name || ""}`.trim();

    return fullName || "Unknown Contact";
  };

  const getContactPhone = (contact) => {
    return (
      contact?.phone ||
      contact?.phone_number ||
      contact?.mobile_phone ||
      contact?.mobile_number ||
      contact?.work_phone ||
      contact?.corporate_phone ||
      contact?.sanitized_phone ||
      contact?.organization_phone ||
      contact?.direct_phone ||
      contact?.personal_phone ||
      contact?.account_phone ||
      "Not Available"
    );
  };

  const normalizeContact = (contact) => {
    return {
      name: getContactFullName(contact),
      first_name: contact?.first_name || "",
      last_name: contact?.last_name || "",
      title: contact?.title || contact?.job_title || contact?.headline || "Unknown Title",
      email: contact?.email || contact?.email_address || "Not Available",
      phone: getContactPhone(contact),
      linkedin_url:
        contact?.linkedin_url ||
        contact?.linkedin ||
        contact?.person_linkedin_url ||
        "Not Available",
      city: contact?.city || "",
      state: contact?.state || "",
      country: contact?.country || "",
      seniority: contact?.seniority || "",
      department: contact?.department || ""
    };
  };

  const normalizeLead = (item, selectedRegion) => {
    return {
      company_name:
        item.company_name ||
        item.name ||
        item.organization_name ||
        item.account_name ||
        "Unknown Company",

      industry:
        item.industry ||
        item.primary_industry ||
        item.industry_type ||
        item.category ||
        "Unknown",

      annual_revenue_usd:
        item.annual_revenue_usd ||
        item.estimated_annual_revenue ||
        item.organization_revenue ||
        item.revenue ||
        null,

      employee_count:
        item.employee_count ||
        item.estimated_num_employees ||
        item.employees ||
        item.num_employees ||
        null,

      region:
        item.region ||
        item.country ||
        item.state ||
        item.city ||
        selectedRegion,

      lead_score:
        item.lead_score ||
        item.score ||
        item.evaluation_score ||
        item.fit_score ||
        75,

      recommended_pitch:
        item.recommended_pitch ||
        item.pitch ||
        item.reason ||
        item.description ||
        "This organization appears relevant for digital ad-space outreach based on available company signals.",

      reason:
        item.reason ||
        item.short_description ||
        item.description ||
        "Company discovered from Apollo search results.",

      website_url:
        item.website_url ||
        item.website ||
        item.organization_website_url ||
        null,

      linkedin_url:
        item.linkedin_url ||
        item.linkedin ||
        item.organization_linkedin_url ||
        null,

      contacts: Array.isArray(item.contacts)
        ? item.contacts.map((contact) => normalizeContact(contact))
        : []
    };
  };

  const extractLeadsFromResponse = (data) => {
    const rawLeads =
      data?.leads ||
      data?.data?.leads ||
      data?.accounts ||
      data?.organizations ||
      data?.data?.accounts ||
      data?.data?.organizations ||
      data?.result?.leads ||
      data?.result?.accounts ||
      data?.result?.organizations ||
      [];

    if (!Array.isArray(rawLeads)) return [];

    return rawLeads.map((item) => normalizeLead(item, region));
  };

  const generateLeads = async () => {
    if (!industries.length) {
      alert("Please select at least one industry.");
      return;
    }

    setPage("leads");
    setRunStatus("Running");
    resetLeadState();

    const runId = `RUN-${Date.now()}`;
    setSelectedRun(runId);

    const payload = {
      database_provider: normalizeDatabaseProvider(databaseProvider),
      gpt_model: gptModel,
      region,
      industries,
      campaign_goal: campaignGoal,
      lead_count: Number(leadCount),
      max_contacts_per_company: Number(maxContacts),
      min_annual_revenue_usd: Number(minRevenue),
      min_employees: Number(minEmployees),
      branded_organization_required: brandedRequired,
      market_presence_required: marketPresenceRequired
    };

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(errorText || "Backend lead generation failed");
      }

      const data = await response.json();

      console.log("FULL BACKEND RESPONSE:", data);

      const finalLeads = extractLeadsFromResponse(data);

      console.log("EXTRACTED LEADS:", finalLeads);

      const finalStatus =
        finalLeads.length > 0 ? "Completed" : "Completed - No Leads Found";

      setLeads(finalLeads);
      setRunStatus(finalStatus);

      const runRecord = {
        id: runId,
        status: finalStatus,
        leads: finalLeads,
        payload,
        rawResponse: data,
        timestamp: new Date().toLocaleString()
      };

      saveRun(runRecord);
      saveToLocalLeadDb(runId, finalLeads, payload, data);
    } catch (error) {
      console.error("Lead generation failed:", error);

      setLeads([]);
      setRunStatus("Failed");

      saveRun({
        id: runId,
        status: "Failed",
        leads: [],
        payload,
        error: String(error?.message || error),
        timestamp: new Date().toLocaleString()
      });

      alert(
        "Live lead generation failed. Please check FastAPI logs, Apollo API key, OpenAI key, or backend endpoint."
      );
    }
  };

  const handleRunChange = (runId) => {
    setSelectedRun(runId);

    const selected = runs.find((run) => run.id === runId);

    if (selected) {
      setLeads(selected.leads || []);
      setRunStatus(selected.status || "Unknown");
      setApprovedRows({});
      setRejectedRows({});
      setSelectedRows({});
      setSelectedContacts({});
      setVisibleContacts({});
      setActiveLead(null);
      setEnrichModalOpen(false);
      setContactModalOpen(false);
    }
  };

  const approveLead = (index) => {
    setApprovedRows({ ...approvedRows, [index]: true });
    setRejectedRows({ ...rejectedRows, [index]: false });
    setActiveLead(leads[index]);
    setSelectedContacts({});
    setVisibleContacts({});
    setEnrichModalOpen(true);
  };

  const rejectLead = (index) => {
    setRejectedRows({ ...rejectedRows, [index]: true });
    setApprovedRows({ ...approvedRows, [index]: false });
  };

  const openContactsModal = (lead, index) => {
    if (!selectedRows[index]) return;

    setActiveLead(lead);
    setSelectedContacts({});
    setVisibleContacts({});
    setContactModalOpen(true);
  };

  const toggleRowSelection = (index) => {
    setSelectedRows({ ...selectedRows, [index]: !selectedRows[index] });
  };

  const toggleContactVisibility = (index) => {
    setVisibleContacts({
      ...visibleContacts,
      [index]: !visibleContacts[index]
    });
  };

  const toggleContactSelection = (index) => {
    setSelectedContacts({
      ...selectedContacts,
      [index]: !selectedContacts[index]
    });
  };

  const maskValue = (value) => {
    if (!value || value === "Not Available") return "Not Available";
    return "••••••••••••••••";
  };

  const cost = useMemo(() => {
    const totalContacts = activeLead?.contacts?.length || 0;
    const evaluationTokens = 2800;
    const scoringTokens = 1700;
    const pitchTokens = 900;
    const totalTokens = evaluationTokens + scoringTokens + pitchTokens;
    const apolloCredits = totalContacts;
    const openAiCost = (totalTokens / 1000) * 0.0006;
    const apolloCost = apolloCredits * 0.08;

    return {
      totalContacts,
      evaluationTokens,
      scoringTokens,
      pitchTokens,
      totalTokens,
      apolloCredits,
      openAiCost: openAiCost.toFixed(4),
      apolloCost: apolloCost.toFixed(2),
      totalCost: (openAiCost + apolloCost).toFixed(2)
    };
  }, [activeLead]);

  const summary = useMemo(() => {
    const total = leads.length;
    const approved = Object.values(approvedRows).filter(Boolean).length;
    const rejected = Object.values(rejectedRows).filter(Boolean).length;

    const avgScore =
      total > 0
        ? Math.round(
            leads.reduce((sum, lead) => sum + (lead.lead_score || 0), 0) / total
          )
        : 0;

    return {
      total,
      approved,
      rejected,
      avgScore,
      estimatedCost: (total * 0.11).toFixed(2),
      localDbRecords: localLeadDb.length
    };
  }, [leads, approvedRows, rejectedRows, localLeadDb]);

  const getSelectedContactData = () => {
    const contacts = activeLead?.contacts || [];
    return contacts.filter((_, index) => selectedContacts[index]);
  };

  const downloadJSON = () => {
    const data = getSelectedContactData();

    if (data.length === 0) {
      alert("Please select at least one contact before downloading.");
      return;
    }

    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json"
    });

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");

    a.href = url;
    a.download = "selected_contacts.json";
    a.click();

    URL.revokeObjectURL(url);
  };

  const downloadExcel = () => {
    const data = getSelectedContactData();

    if (data.length === 0) {
      alert("Please select at least one contact before downloading.");
      return;
    }

    const worksheet = XLSX.utils.json_to_sheet(data);
    const workbook = XLSX.utils.book_new();

    XLSX.utils.book_append_sheet(workbook, worksheet, "Selected Contacts");
    XLSX.writeFile(workbook, "selected_contacts.xlsx");
  };

  if (page === "home") {
    return (
      <div className="homePage">
        <div className="heroBox">
          <div className="badge">Agentic AI Lead Intelligence</div>

          <h1>Ad Space Monetization Lead Generator</h1>

          <p>
            This project helps media and digital ad-sales teams discover branded
            organizations with strong revenue, employee strength, market presence,
            and advertisement spending probability.
          </p>

          <p>
            Apollo.io is used for company and contact discovery. OpenAI is used
            for industry classification, campaign-fit evaluation, scoring, pitch
            generation, and compliance reasoning.
          </p>

          <button className="linkButton" onClick={() => setPage("config")}>
            Generate Leads
          </button>
        </div>
      </div>
    );
  }

  if (page === "config") {
    return (
      <div className="configPage">
        <div className="configHeader">
          <div>
            <h1>Lead Generator Configuration</h1>
            <p>
              Select data source, model, industry filters, and qualification
              rules.
            </p>
          </div>

          <button className="secondaryBtn" onClick={() => setPage("home")}>
            Back to Home
          </button>
        </div>

        <section className="configCard">
          <div className="agentStrip">
            <div>
              <Search size={18} />
              Discovery Agent
              <span>Industry Classification Enabled</span>
            </div>

            <div>
              <Brain size={18} />
              GPT Reasoning
              <span>{gptModel}</span>
            </div>

            <div>
              <Database size={18} />
              Database
              <span>{databaseProvider}</span>
            </div>
          </div>

          <div className="formGrid">
            <div className="field">
              <label>Database</label>
              <select
                value={databaseProvider}
                onChange={(event) => setDatabaseProvider(event.target.value)}
              >
                {DATABASE_OPTIONS.map((db) => (
                  <option key={db}>{db}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label>GPT Model</label>
              <select
                value={gptModel}
                onChange={(event) => setGptModel(event.target.value)}
              >
                {GPT_MODELS.map((model) => (
                  <option key={model}>{model}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label>Number of Leads</label>
              <input
                type="number"
                min="1"
                max="100"
                value={leadCount}
                onChange={(event) => setLeadCount(event.target.value)}
              />
            </div>

            <div className="field">
              <label>Business Region</label>
              <select
                value={region}
                onChange={(event) => setRegion(event.target.value)}
              >
                {GLOBAL_REGIONS.map((regionOption) => (
                  <option key={regionOption}>{regionOption}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label>Minimum Revenue USD</label>
              <input
                type="number"
                value={minRevenue}
                onChange={(event) => setMinRevenue(event.target.value)}
              />
            </div>

            <div className="field">
              <label>Minimum Employee Size</label>
              <input
                type="number"
                value={minEmployees}
                onChange={(event) => setMinEmployees(event.target.value)}
              />
            </div>

            <div className="field">
              <label>Contacts Per Company</label>
              <input
                type="number"
                min="1"
                max="25"
                value={maxContacts}
                onChange={(event) => setMaxContacts(event.target.value)}
              />
            </div>
          </div>

          <div className="filterBox">
            <div className="sectionTitle">
              <Filter size={18} />
              Industry Classification Filter
            </div>

            <div className="checks">
              <label>
                <input
                  type="checkbox"
                  checked={brandedRequired}
                  onChange={(event) => setBrandedRequired(event.target.checked)}
                />
                Branded organization required
              </label>

              <label>
                <input
                  type="checkbox"
                  checked={marketPresenceRequired}
                  onChange={(event) =>
                    setMarketPresenceRequired(event.target.checked)
                  }
                />
                Strong market presence required
              </label>
            </div>
          </div>

          <div className="industryBox">
            <div className="sectionTitle">Select Industry Type</div>

            <div className="chips">
              {INDUSTRY_OPTIONS.map((industry) => (
                <button
                  key={industry}
                  className={industries.includes(industry) ? "chip active" : "chip"}
                  onClick={() => toggleIndustry(industry)}
                  type="button"
                >
                  {industry}
                </button>
              ))}
            </div>
          </div>

          <div className="field full">
            <label>Campaign Goal</label>
            <textarea
              value={campaignGoal}
              onChange={(event) => setCampaignGoal(event.target.value)}
            />
          </div>

          <div className="agentChecklist">
            {[
              "Discovery Agent",
              "Industry Classification Agent",
              "Campaign Signal Agent",
              "Lead Scoring Agent",
              "Pitch Agent",
              "Compliance Agent",
              "Contact Enrichment Agent",
              "Cost and Token Tracking Agent"
            ].map((agent) => (
              <span key={agent}>
                <CheckCircle size={15} />
                {agent}
              </span>
            ))}
          </div>

          <div className="configActions">
            <button className="dangerBtn" onClick={clearRuns}>
              Clear Run History
            </button>

            <button className="primaryBtn" onClick={generateLeads}>
              Generate Leads
            </button>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="appPage">
      <header className="topbar">
        <div>
          <h1>Generated Leads</h1>
          <p>Review, approve, enrich, and export contacts.</p>
        </div>

        <button className="secondaryBtn" onClick={() => setPage("config")}>
          Back to Configuration
        </button>
      </header>

      <section className="runBar">
        <div
          className={`runStatus ${runStatus
            .toLowerCase()
            .replaceAll(" ", "-")}`}
        >
          <Activity size={18} />
          Run Status: {runStatus}
        </div>

        <select
          value={selectedRun}
          onChange={(event) => handleRunChange(event.target.value)}
        >
          {runs.length === 0 ? (
            <option>No runs yet</option>
          ) : (
            runs.map((run) => (
              <option key={run.id} value={run.id}>
                {run.id} | {run.status} | {run.timestamp}
              </option>
            ))
          )}
        </select>
      </section>

      <section className="summaryCards">
        <div>
          <span>Total Leads</span>
          <strong>{summary.total}</strong>
        </div>

        <div>
          <span>Approved</span>
          <strong>{summary.approved}</strong>
        </div>

        <div>
          <span>Rejected</span>
          <strong>{summary.rejected}</strong>
        </div>

        <div>
          <span>Average Score</span>
          <strong>{summary.avgScore}</strong>
        </div>

        <div>
          <span>Estimated Cost</span>
          <strong>${summary.estimatedCost}</strong>
        </div>

        <div>
          <span>Local DB Records</span>
          <strong>{summary.localDbRecords}</strong>
        </div>
      </section>

      <main className="tableWrapper">
        {runStatus === "Running" ? (
          <div className="loadingBox">
            Agents are running discovery, scoring, and classification...
          </div>
        ) : leads.length === 0 ? (
          <div className="loadingBox">
            No leads available for this run. Check browser console and backend
            response shape.
          </div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Select</th>
                <th>Company Name</th>
                <th>Industry Type</th>
                <th>Revenue</th>
                <th>Employee Size</th>
                <th>Region</th>
                <th>Contacts</th>
                <th>Evaluation Score</th>
                <th>Decision</th>
              </tr>
            </thead>

            <tbody>
              {leads.map((lead, index) => (
                <tr key={`${lead.company_name}-${index}`}>
                  <td>
                    <input
                      type="checkbox"
                      checked={!!selectedRows[index]}
                      onChange={() => toggleRowSelection(index)}
                    />
                  </td>

                  <td>
                    <button
                      className="companyLink"
                      onClick={() => openContactsModal(lead, index)}
                      title={
                        selectedRows[index]
                          ? "Open enriched contacts"
                          : "Select this row first to open contacts"
                      }
                    >
                      {lead.company_name}
                    </button>
                  </td>

                  <td>{lead.industry || "Unknown"}</td>

                  <td>
                    {lead.annual_revenue_usd
                      ? `$${Number(lead.annual_revenue_usd).toLocaleString()}`
                      : "Unknown"}
                  </td>

                  <td>{lead.employee_count || "Unknown"}</td>

                  <td>{lead.region || region}</td>

                  <td>{lead.contacts?.length || 0}</td>

                  <td>
                    <span className="scorePill">{lead.lead_score || 0}</span>
                  </td>

                  <td>
                    <div className="actionGroup">
                      <button
                        className={
                          approvedRows[index]
                            ? "approveBtn active"
                            : "approveBtn"
                        }
                        onClick={() => approveLead(index)}
                      >
                        Approve
                      </button>

                      <button
                        className={
                          rejectedRows[index] ? "rejectBtn active" : "rejectBtn"
                        }
                        onClick={() => rejectLead(index)}
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </main>

      {enrichModalOpen && (
        <div className="modalOverlay">
          <div className="centerModal">
            <div className="modalHeader">
              <div>
                <h2>Lead Enrichment Summary</h2>
                <p>{activeLead?.company_name}</p>
              </div>

              <button
                className="iconBtn"
                onClick={() => setEnrichModalOpen(false)}
              >
                <X size={20} />
              </button>
            </div>

            <div className="leadPreview">
              <h3>{activeLead?.company_name}</h3>
              <p>{activeLead?.recommended_pitch || activeLead?.reason}</p>

              <div className="leadTags">
                <span>{activeLead?.industry || "Unknown Industry"}</span>
                <span>{activeLead?.region || region}</span>
                <span>Score {activeLead?.lead_score || 0}</span>
              </div>
            </div>

            <div className="summaryGrid">
              <div className="summaryCard">
                <span>Total Contacts</span>
                <strong>{cost.totalContacts}</strong>
              </div>

              <div className="summaryCard">
                <span>Total Tokens</span>
                <strong>{cost.totalTokens}</strong>
              </div>

              <div className="summaryCard">
                <span>Evaluation Tokens</span>
                <strong>{cost.evaluationTokens}</strong>
              </div>

              <div className="summaryCard">
                <span>Scoring Tokens</span>
                <strong>{cost.scoringTokens}</strong>
              </div>

              <div className="summaryCard">
                <span>Pitch Tokens</span>
                <strong>{cost.pitchTokens}</strong>
              </div>

              <div className="summaryCard">
                <span>Apollo Credits</span>
                <strong>{cost.apolloCredits}</strong>
              </div>

              <div className="summaryCard">
                <span>OpenAI Cost</span>
                <strong>${cost.openAiCost}</strong>
              </div>

              <div className="summaryCard">
                <span>Apollo Cost</span>
                <strong>${cost.apolloCost}</strong>
              </div>

              <div className="summaryCard highlight">
                <span>Total Cost</span>
                <strong>${cost.totalCost}</strong>
              </div>
            </div>

            <div className="modalActions">
              <button
                className="secondaryBtn"
                onClick={() => setEnrichModalOpen(false)}
              >
                Close
              </button>

              <button
                className="primaryBtn"
                onClick={() => {
                  setEnrichModalOpen(false);
                  setContactModalOpen(true);
                }}
              >
                View Enriched Contacts
              </button>
            </div>
          </div>
        </div>
      )}

      {contactModalOpen && (
        <div className="modalOverlay">
          <div className="contactModal horizontalContactModal">
            <div className="modalHeader">
              <div>
                <h2>Enriched Marketing Contacts</h2>
                <p>{activeLead?.company_name}</p>
              </div>

              <button
                className="iconBtn"
                onClick={() => setContactModalOpen(false)}
              >
                <X size={20} />
              </button>
            </div>

            <div className="horizontalContactList">
              {(activeLead?.contacts || []).length === 0 ? (
                <div className="emptyContacts">
                  No marketing contacts were returned from Apollo.
                </div>
              ) : (
                activeLead.contacts.map((contact, index) => (
                  <div className="horizontalContactCard" key={index}>
                    <div className="contactTop">
                      <div>
                        <h3>{contact.name || "Unknown Contact"}</h3>
                        <p>{contact.title || "Unknown Title"}</p>
                      </div>

                      <input
                        type="checkbox"
                        checked={!!selectedContacts[index]}
                        onChange={() => toggleContactSelection(index)}
                      />
                    </div>

                    <div className="contactBody">
                      <div className="contactRow">
                        <strong>Full Name:</strong>
                        <span>{contact.name || "Unknown Contact"}</span>
                      </div>

                      <div className="contactRow">
                        <strong>Email:</strong>
                        <span>
                          {visibleContacts[index]
                            ? contact.email || "Not Available"
                            : maskValue(contact.email)}
                        </span>
                      </div>

                      <div className="contactRow">
                        <strong>Phone:</strong>
                        <span>{contact.phone || "Not Available"}</span>
                      </div>

                      <div className="contactRow">
                        <strong>LinkedIn:</strong>
                        <span>
                          {visibleContacts[index]
                            ? contact.linkedin_url || "Not Available"
                            : maskValue(contact.linkedin_url)}
                        </span>
                      </div>

                      <div className="contactRow">
                        <strong>Location:</strong>
                        <span>
                          {[contact.city, contact.state, contact.country]
                            .filter(Boolean)
                            .join(", ") || "Not Available"}
                        </span>
                      </div>

                      <div className="contactRow">
                        <strong>Department:</strong>
                        <span>{contact.department || "Not Available"}</span>
                      </div>
                    </div>

                    <div className="contactActions">
                      <button
                        className="secondaryBtn"
                        onClick={() => toggleContactVisibility(index)}
                      >
                        {visibleContacts[index] ? (
                          <>
                            <EyeOff size={16} />
                            Hide Email/LinkedIn
                          </>
                        ) : (
                          <>
                            <Eye size={16} />
                            Reveal Email/LinkedIn
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="downloadBar">
              <button className="secondaryBtn" onClick={downloadJSON}>
                <Download size={16} />
                Download JSON
              </button>

              <button className="primaryBtn" onClick={downloadExcel}>
                <Download size={16} />
                Download Excel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;