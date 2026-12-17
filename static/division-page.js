const divisionData = {
  medicine: {
    name: "Medicine",
    headline: "Health starts with understanding people.",
    summary: "MELTS Medicine helps students explore care, problem solving, health systems, and the human story behind science.",
    careers: [
      {
        title: "Cardiologist",
        description: "A cardiologist studies and cares for the heart and blood vessels.",
        subjects: "Biology, chemistry",
        skills: "Listening, observation, teamwork",
        fact: "The heart beats about 100,000 times each day.",
        pathway: "High school science, college, medical school"
      },
      {
        title: "Neurologist",
        description: "A neurologist studies the brain, spinal cord, and nervous system.",
        subjects: "Biology, anatomy",
        skills: "Problem solving, patience",
        fact: "Your brain uses many cells to send fast signals.",
        pathway: "High school science, college, medical school"
      }
    ]
  },
  engineering: {
    name: "Engineering",
    headline: "Build smarter solutions for the real world.",
    summary: "MELTS Engineering encourages students to design, test, iterate, and innovate through hands-on learning.",
    careers: [
      {
        title: "Biomedical Engineer",
        description: "A biomedical engineer designs tools that improve healthcare.",
        subjects: "Physics, biology, math",
        skills: "Design, testing, creativity",
        fact: "Artificial limbs and heart monitors often begin with engineering.",
        pathway: "High school STEM, college engineering"
      },
      {
        title: "Civil Engineer",
        description: "A civil engineer plans bridges, roads, and safe public spaces.",
        subjects: "Math, physics",
        skills: "Planning, communication",
        fact: "Civil engineers help communities build resilient places.",
        pathway: "High school STEM, college engineering"
      }
    ]
  },
  law: {
    name: "Law",
    headline: "Equity, rights, and civic leadership matter.",
    summary: "MELTS Law introduces students to ethics, justice, policy, and how legal systems shape community life.",
    careers: [
      {
        title: "Attorney",
        description: "An attorney advises people and represents them in legal matters.",
        subjects: "History, English, civics",
        skills: "Research, speaking, reasoning",
        fact: "Lawyers use evidence and clear arguments.",
        pathway: "High school civics, college, law school"
      },
      {
        title: "Forensic Specialist",
        description: "A forensic specialist examines evidence and explains findings.",
        subjects: "Science, math",
        skills: "Observation, accuracy",
        fact: "Small details can help answer important questions.",
        pathway: "High school science, college forensics"
      }
    ]
  },
  technology: {
    name: "Technology",
    headline: "Explore the tools shaping tomorrow.",
    summary: "MELTS Technology blends coding, digital literacy, AI, and creativity to help students think critically in a digital world.",
    careers: [
      {
        title: "Software Developer",
        description: "A software developer creates applications and digital tools.",
        subjects: "Computer science, math",
        skills: "Coding, debugging, teamwork",
        fact: "A single app can contain thousands of small instructions.",
        pathway: "High school coding, college or technical training"
      },
      {
        title: "Cybersecurity Analyst",
        description: "A cybersecurity analyst protects computers and information.",
        subjects: "Computer science, math",
        skills: "Critical thinking, ethics",
        fact: "Strong passwords are one layer of digital safety.",
        pathway: "High school STEM, college or cybersecurity certification"
      }
    ]
  },
  science: {
    name: "Science",
    headline: "Ask bold questions and test ideas.",
    summary: "MELTS Science supports discovery, experimentation, and exploration with a focus on evidence and curiosity.",
    careers: [
      {
        title: "Microbiologist",
        description: "A microbiologist studies tiny organisms.",
        subjects: "Biology, chemistry",
        skills: "Observation, careful testing",
        fact: "Many microbes are helpful to people and ecosystems.",
        pathway: "High school science, college science"
      },
      {
        title: "Environmental Scientist",
        description: "An environmental scientist studies how nature and people interact.",
        subjects: "Earth science, biology",
        skills: "Research, data analysis",
        fact: "Small changes in ecosystems can affect many species.",
        pathway: "High school science, college environmental science"
      }
    ]
  }
};

function createTextElement(tagName, className, text) {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  element.textContent = text;
  return element;
}

function createCareerCard(career, slug, name) {
  const card = createTextElement("article", "info-card career-card", "");
  const badge = createTextElement("span", `badge badge-${slug}`, name);
  card.appendChild(badge);
  card.appendChild(createTextElement("h3", "", career.title));
  card.appendChild(createTextElement("p", "", career.description));

  [
    ["Subjects", career.subjects],
    ["Skills", career.skills],
    ["Did you know?", career.fact],
    ["Possible pathway", career.pathway]
  ].forEach(([label, value]) => {
    const detail = document.createElement("p");
    const strong = createTextElement("strong", "", `${label}: `);
    detail.appendChild(strong);
    detail.appendChild(document.createTextNode(value));
    card.appendChild(detail);
  });

  return card;
}

const requestedSlug = new URLSearchParams(window.location.search).get("slug");
const normalizedSlug = requestedSlug ? requestedSlug.toLowerCase() : "";
const division = Object.prototype.hasOwnProperty.call(divisionData, normalizedSlug)
  ? divisionData[normalizedSlug]
  : null;
const page = document.getElementById("division-content");
const notFound = document.getElementById("division-not-found");

if (division) {
  document.title = `MELTS | ${division.name}`;
  document.getElementById("division-name").textContent = division.name;
  document.getElementById("division-headline").textContent = division.headline;
  document.getElementById("division-summary").textContent = division.summary;
  division.careers.forEach((career) => {
    document.getElementById("career-cards").appendChild(
      createCareerCard(career, normalizedSlug, division.name)
    );
  });
  page.hidden = false;
} else {
  notFound.hidden = false;
}
