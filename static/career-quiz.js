// MELTS Career Discovery Quiz.
// Three age levels, each with its own questions, split evenly across the five
// MELTS departments. Answers stay in this page only: nothing is saved or sent.
(() => {
  const app = document.getElementById('career-quiz');
  if (!app) return;
  const divisionUrl = app.dataset.divisionUrl || 'division.html?slug=';

  /* ---------- Departments ---------- */
  const DEPTS = {
    M: { name: 'Medicine', slug: 'medicine', color: '#4f9cf0', icon: '🩺',
      why: 'you like caring for others and keeping people and animals healthy' },
    E: { name: 'Engineering', slug: 'engineering', color: '#e5487a', icon: '⚙️',
      why: 'you like building, fixing, and designing things that work' },
    L: { name: 'Law', slug: 'law', color: '#c8901c', icon: '⚖️',
      why: 'you care about fairness, rules, and standing up for people' },
    T: { name: 'Technology', slug: 'technology', color: '#a57ff0', icon: '💻',
      why: 'you like computers, coding, and inventing with technology' },
    S: { name: 'Science', slug: 'science', color: '#4aab3c', icon: '🔬',
      why: 'you are curious about how nature and the universe work' },
  };
  const ORDER = ['M', 'E', 'L', 'T', 'S'];

  // An answer gives 2 points to its main department (p) and 1 point to an
  // optional second department (x). h is a short career hint shown under it.
  const a = (e, t, p, x = null, h = '') => ({ e, t, p, x, h });

  /* ---------- Questions (dept = the department the question is written for) ---------- */
  const LEVELS = {
    elementary: {
      label: 'Elementary School', grades: 'Grades K–5', icon: '🎈',
      intro: 'Pick the answer that sounds the most fun to you. There are no wrong answers!',
      questions: [
        { dept: 'M', q: 'Your friend falls and scrapes their knee on the playground. What do you do first?', a: [
          a('🩹', 'Get a bandage and help them feel better', 'M'),
          a('🔍', 'Look at what made them trip', 'S', 'E'),
          a('📢', 'Tell a grown-up so the playground can be made safer', 'L'),
          a('🛠️', 'Think of a way to fix the bumpy spot', 'E'),
        ] },
        { dept: 'E', q: 'You have a giant box of building blocks. What do you build?', a: [
          a('🏰', 'A tall tower that will not fall down', 'E'),
          a('🚀', 'A robot or rocket that could really move', 'T', 'E'),
          a('🏥', 'A hospital for toy animals', 'M'),
          a('🌋', 'A volcano, to see what happens when it erupts', 'S'),
        ] },
        { dept: 'L', q: 'Two friends both want the same swing. What would you do?', a: [
          a('⚖️', 'Make a fair rule, like taking turns', 'L'),
          a('⏱️', 'Use a timer so each friend gets the same time', 'T', 'L'),
          a('💛', 'Check that both friends are feeling okay', 'M'),
          a('🛝', 'Draw a plan for a playground with more swings', 'E'),
        ] },
        { dept: 'T', q: 'Which game sounds the most fun to play?', a: [
          a('🎮', 'Making your very own video game', 'T'),
          a('🧩', 'A puzzle where you build a machine', 'E'),
          a('🕵️', 'A mystery game where you solve the case', 'L'),
          a('🔭', 'A game about exploring outer space', 'S'),
        ] },
        { dept: 'S', q: 'Where would you most like to spend a whole day?', a: [
          a('🐠', 'Under the sea with fish and coral', 'S'),
          a('🏗️', 'At a building site with giant machines', 'E'),
          a('🏛️', 'In a courtroom, watching how big decisions are made', 'L'),
          a('🏥', 'In a hospital, helping the nurses', 'M'),
        ] },
        { dept: 'M', q: 'You get to spend a day at an animal hospital. Which job do you pick?', a: [
          a('🐶', 'Help take care of a sick puppy', 'M'),
          a('🧪', 'Look at animal fur under a microscope', 'S'),
          a('💻', 'Use the computer to keep track of every animal', 'T'),
          a('📋', 'Make sure every animal is treated kindly and fairly', 'L', 'M'),
        ] },
        { dept: 'E', q: 'Your favorite toy car stops working. What do you do?', a: [
          a('🔧', 'Open it up and fix it yourself', 'E'),
          a('🔋', 'Check if the batteries need changing', 'T'),
          a('🩹', 'Set up a toy-car hospital and nurse it back to health', 'M'),
          a('🤝', 'Ask the store if they will fix it fairly', 'L'),
        ] },
        { dept: 'L', q: 'If you were in charge of your class for one day, what would you do?', a: [
          a('📜', 'Make class rules that everyone votes on', 'L'),
          a('🌱', 'Start a class garden experiment', 'S'),
          a('🖥️', 'Make a fun website for the class', 'T'),
          a('🍎', 'Teach everyone about healthy snacks', 'M'),
        ] },
        { dept: 'T', q: 'You can invent a helper robot. What does it do?', a: [
          a('🤖', 'Answers any question you ask it', 'T'),
          a('🩺', 'Helps doctors take care of sick people', 'M', 'T'),
          a('🧹', 'Builds and fixes things around the house', 'E'),
          a('🐾', 'Studies animals deep in the jungle', 'S'),
        ] },
        { dept: 'S', q: 'You find a strange, sparkly rock on a walk. What do you do?', a: [
          a('🔬', 'Look closely to find out what it is made of', 'S'),
          a('📸', 'Take a photo and look it up on a tablet', 'T'),
          a('🎨', 'Use it to build something cool', 'E'),
          a('🗺️', 'Find out who owns the land before you take it', 'L'),
        ] },
      ],
    },

    middle: {
      label: 'Middle School', grades: 'Grades 6–8', icon: '🧭',
      intro: 'Choose the answer that sounds most like you. Each answer names a real job you might not have heard of yet.',
      questions: [
        { dept: 'M', q: 'A flu is spreading through your school. Which job would you want on the team?', a: [
          a('🤒', 'Help sick students feel better', 'M', null, 'Like a school nurse'),
          a('🗺️', 'Track where it is spreading using maps and data', 'S', 'M', 'Like an epidemiologist, a "disease detective"'),
          a('📱', 'Make an app that reminds everyone to wash their hands', 'T', null, 'Like an app developer'),
          a('📝', 'Write a school health rule everyone has to follow', 'L', 'M', 'Like a public health official'),
        ] },
        { dept: 'E', q: 'Your town floods after every big storm. What part would you take on?', a: [
          a('🌉', 'Design better drains and flood walls', 'E', null, 'Like a civil engineer, who designs roads, bridges, and water systems'),
          a('⛈️', 'Study the weather to predict the next storm', 'S', null, 'Like a meteorologist'),
          a('📡', 'Build an alert system that warns families before it floods', 'T', 'E', 'Like an emergency systems engineer'),
          a('🚑', 'Care for people who get hurt in the storm', 'M', null, 'Like a paramedic'),
        ] },
        { dept: 'L', q: 'Someone posts a mean rumor about a classmate online. What would you do?', a: [
          a('⚖️', 'Figure out which rules were broken and what would be fair', 'L', null, 'Like a mediator, who helps people settle conflicts'),
          a('🛡️', 'Report the post and help get it taken down', 'T', null, 'Like a content moderator'),
          a('💬', 'Check in on how your classmate is feeling', 'M', null, 'Like a school counselor'),
          a('📊', 'Find out why rumors spread so fast online', 'S', null, 'Like a social scientist'),
        ] },
        { dept: 'T', q: 'Which would you most like to create?', a: [
          a('📲', 'An app that people use every day', 'T', null, 'Like a software developer'),
          a('♻️', 'A machine that sorts recycling by itself', 'E', 'T', 'Like a robotics engineer'),
          a('🔒', 'A guide that explains kids\' rights and privacy online', 'L', 'T', 'Like a privacy lawyer'),
          a('🪐', 'A model that shows how the planets move', 'S', null, 'Like an astronomer'),
        ] },
        { dept: 'S', q: 'You can go on any field trip. Where do you go?', a: [
          a('🌿', 'A rainforest, to discover new species', 'S', null, 'Like a biologist'),
          a('🚀', 'A space center, to watch a rocket launch', 'E', null, 'Like an aerospace engineer'),
          a('🏥', 'A children\'s hospital, to see how doctors work', 'M', null, 'Like a pediatrician, a doctor for kids'),
          a('🕹️', 'A studio where video games are made', 'T', null, 'Like a game designer'),
        ] },
        { dept: 'M', q: 'Which after-school club would you join?', a: [
          a('⛑️', 'First aid club, learning to help in emergencies', 'M', null, 'Like an EMT (emergency medical technician)'),
          a('🤖', 'Robotics club, building robots for competitions', 'E', 'T', 'Like a mechatronics engineer'),
          a('🎤', 'Debate club, arguing both sides of big issues', 'L', null, 'Like a trial lawyer'),
          a('🦋', 'Nature club, studying plants and animals outside', 'S', null, 'Like an ecologist'),
        ] },
        { dept: 'E', q: 'Which science-class project would you pick?', a: [
          a('🌁', 'Build a craft-stick bridge that holds the most weight', 'E', null, 'Like a structural engineer'),
          a('👾', 'Code a game that teaches other students', 'T', null, 'Like a game developer'),
          a('🫀', 'Build a model heart that really pumps', 'M', 'E', 'Like a cardiologist, a heart doctor'),
          a('👩‍⚖️', 'Act out a mock trial about a famous case', 'L', null, 'Like a judge or attorney'),
        ] },
        { dept: 'L', q: 'Which TV show sounds most interesting?', a: [
          a('🕵️', 'A detective figuring out who did it', 'L', null, 'Like a detective or investigator'),
          a('🏥', 'A busy hospital emergency room', 'M', null, 'Like an ER doctor'),
          a('🛠️', 'Inventors building amazing machines', 'E', null, 'Like an inventor or product engineer'),
          a('💻', 'Hackers protecting a city\'s computers', 'T', null, 'Like a cybersecurity expert'),
        ] },
        { dept: 'T', q: 'Your school\'s computers catch a virus. What do you do?', a: [
          a('🔎', 'Figure out how it got in and stop it', 'T', null, 'Like a cybersecurity analyst'),
          a('📋', 'Write rules for using school computers safely', 'L', null, 'Like a policy writer'),
          a('🧫', 'Test which computers are infected and why', 'S', 'T', 'Like a lab scientist'),
          a('🤗', 'Help classmates who lost their work stay calm', 'M', null, 'Like a counselor'),
        ] },
        { dept: 'S', q: 'All the fish in a nearby lake suddenly disappear. What do you want to do?', a: [
          a('💧', 'Test the water to find out what changed', 'S', null, 'Like an environmental scientist'),
          a('🏭', 'Find out if a factory broke pollution laws', 'L', null, 'Like an environmental lawyer'),
          a('🧽', 'Build a filter to clean the water', 'E', null, 'Like an environmental engineer'),
          a('📡', 'Put sensors in the lake that send live data', 'T', 'S', 'Like a data engineer'),
        ] },
        { dept: 'M', q: 'Your grandparent has trouble walking. How would you help?', a: [
          a('🧘', 'Teach them exercises to get stronger', 'M', null, 'Like a physical therapist'),
          a('🦯', 'Design a lighter, easier-to-use walker', 'E', 'M', 'Like a biomedical engineer'),
          a('♿', 'Make sure their building has the ramps the law requires', 'L', null, 'Like a disability rights advocate'),
          a('🔊', 'Set up a smart speaker that can call for help', 'T', null, 'Like a tech support specialist'),
        ] },
        { dept: 'E', q: 'You are on a team making a new playground. What is your job?', a: [
          a('🧗', 'Make sure everything is strong and safe to climb', 'E', null, 'Like a mechanical engineer'),
          a('🧑‍🦽', 'Make sure kids who use wheelchairs can play too', 'L', 'E', 'Like an accessibility advocate'),
          a('💡', 'Add light-up games that react when you touch them', 'T', 'E', 'Like an electrical engineer'),
          a('🌳', 'Pick plants and materials that are good for nature', 'S', null, 'Like an environmental scientist'),
        ] },
        { dept: 'L', q: 'Your school wants a new rule about phones. How do you get involved?', a: [
          a('🗣️', 'Write a speech that argues your side', 'L', null, 'Like a lawyer'),
          a('📈', 'Survey students and graph the results', 'S', 'T', 'Like a data scientist'),
          a('🗄️', 'Design phone lockers for every classroom', 'E', null, 'Like a product designer'),
          a('😴', 'Research how screen time affects sleep', 'M', 'S', 'Like a health researcher'),
        ] },
        { dept: 'T', q: 'Which tool would you most like to learn to use?', a: [
          a('⌨️', 'A coding language for making games and apps', 'T', null, 'Like a programmer'),
          a('🖨️', 'A 3D printer for making your own designs', 'E', null, 'Like a design engineer'),
          a('🔬', 'A microscope for seeing tiny living things', 'S', null, 'Like a microbiologist'),
          a('🩺', 'A stethoscope for listening to heartbeats', 'M', null, 'Like a doctor'),
        ] },
        { dept: 'S', q: 'What kind of question do you love most?', a: [
          a('🌍', '"Why does this happen in nature?"', 'S', null, 'Scientists ask this every day'),
          a('❤️', '"How can I help this person feel better?"', 'M', null, 'Doctors and nurses ask this every day'),
          a('🤔', '"Is this fair, and who gets to decide?"', 'L', null, 'Lawyers and judges ask this every day'),
          a('🔨', '"How can I build this, or make it better?"', 'E', null, 'Engineers ask this every day'),
        ] },
      ],
    },

    high: {
      label: 'High School', grades: 'Grades 9–12', icon: '🎓',
      intro: 'Choose the option that fits you best right now. Each answer points to a real career pathway.',
      questions: [
        { dept: 'M', q: 'A heat wave fills the local hospital. Which role would you want?', a: [
          a('🚑', 'Treat patients directly in the emergency department', 'M', null, 'Emergency physician or ER nurse'),
          a('🌡️', 'Model which neighborhoods are most at risk using climate and health data', 'S', 'M', 'Epidemiologist'),
          a('🖥️', 'Rebuild the triage software so patients are sorted faster', 'T', 'M', 'Health informatics specialist'),
          a('🏙️', 'Push the city to open cooling centers for vulnerable residents', 'L', null, 'Public health policy advisor'),
        ] },
        { dept: 'E', q: 'Your city wants to switch to clean energy. What would you work on?', a: [
          a('🌬️', 'Design wind turbines and solar farms', 'E', null, 'Energy or electrical engineer'),
          a('🔋', 'Research new materials for better batteries', 'S', 'E', 'Materials scientist or chemist'),
          a('🫁', 'Study how cleaner air improves people\'s health', 'M', 'S', 'Public health researcher'),
          a('⚡', 'Build software that balances the power grid in real time', 'T', 'E', 'Grid software engineer'),
        ] },
        { dept: 'L', q: 'A company is collecting students\' data without asking. What would you do?', a: [
          a('⚖️', 'Build a legal case to protect students\' privacy', 'L', null, 'Privacy lawyer'),
          a('🧑‍💻', 'Audit the code to see exactly what is being collected', 'T', null, 'Security engineer'),
          a('📚', 'Study how constant data tracking affects teens', 'S', 'M', 'Behavioral researcher'),
          a('🛠️', 'Design a privacy-first product that replaces it', 'E', 'T', 'Product engineer'),
        ] },
        { dept: 'T', q: 'Which project would you be proudest to build?', a: [
          a('📱', 'An app used by a million people', 'T', null, 'Software engineer'),
          a('🦾', 'A prosthetic hand controlled by muscle signals', 'E', 'M', 'Biomedical engineer'),
          a('🏥', 'A free clinic for a community that really needs one', 'M', 'L', 'Community health physician'),
          a('📣', 'A campaign that changes an unfair law', 'L', null, 'Policy advocate'),
        ] },
        { dept: 'S', q: 'Microplastics are found in your town\'s drinking water. What do you want to do?', a: [
          a('🧪', 'Measure how much is there and trace where it comes from', 'S', null, 'Environmental chemist'),
          a('🚰', 'Design a filtration system that removes it', 'E', null, 'Environmental engineer'),
          a('🫀', 'Study what it does to people\'s health', 'M', 'S', 'Toxicologist'),
          a('🏛️', 'Hold the polluters accountable in court', 'L', null, 'Environmental lawyer'),
        ] },
        { dept: 'M', q: 'Which work environment sounds best for your future?', a: [
          a('🏥', 'A clinic or hospital, working face-to-face with patients', 'M'),
          a('🔬', 'A lab or field site, running experiments', 'S'),
          a('🏗️', 'A workshop or job site, building and testing things', 'E'),
          a('🗂️', 'An office or courtroom, researching and presenting arguments', 'L'),
        ] },
        { dept: 'E', q: 'On a group project, which role do you naturally take?', a: [
          a('🔩', 'The builder: turning the plan into a working prototype', 'E'),
          a('📖', 'The researcher: digging into sources and testing ideas', 'S'),
          a('🤝', 'The negotiator: keeping things fair and presenting to the class', 'L'),
          a('💛', 'The supporter: making sure everyone is okay and on track', 'M'),
        ] },
        { dept: 'L', q: 'What kind of problem do you most enjoy working through?', a: [
          a('🗣️', 'A debate with two sides, where you weigh evidence and decide', 'L'),
          a('🧩', 'A puzzle with one right answer you find by experimenting', 'S'),
          a('⚙️', 'A broken system you can redesign so it works better', 'E'),
          a('🫶', 'A personal problem, where trust and care matter most', 'M'),
        ] },
        { dept: 'T', q: 'How do you like to learn something new?', a: [
          a('💻', 'Trying it on a computer and figuring it out by trial and error', 'T'),
          a('✋', 'Building a physical model with my hands', 'E'),
          a('📊', 'Reading the research and testing ideas step by step', 'S'),
          a('💬', 'Discussing and debating it with other people', 'L'),
        ] },
        { dept: 'S', q: 'Which magazine would you read cover to cover?', a: [
          a('🌌', 'Space, physics, and new discoveries', 'S'),
          a('🧬', 'Health, fitness, and the human body', 'M'),
          a('🤖', 'Gadgets, AI, and the newest tech', 'T'),
          a('🏎️', 'Cars, machines, and how things are built', 'E'),
        ] },
        { dept: 'M', q: 'Which advanced class would you sign up for?', a: [
          a('🫁', 'Anatomy and Physiology', 'M'),
          a('⌨️', 'AP Computer Science', 'T'),
          a('🏛️', 'AP Government and Politics', 'L'),
          a('📐', 'Principles of Engineering', 'E'),
        ] },
        { dept: 'E', q: 'Cracks appear in a bridge in your town. Which part interests you?', a: [
          a('📏', 'Inspecting it and designing the repair', 'E', null, 'Structural engineer'),
          a('🧱', 'Testing concrete and steel samples in a lab', 'S', null, 'Materials scientist'),
          a('🛸', 'Scanning it with drones and sensors for hidden damage', 'T', 'E', 'Drone and sensor technician'),
          a('📜', 'Deciding who is responsible and enforcing safety codes', 'L', null, 'Construction lawyer or building inspector'),
        ] },
        { dept: 'L', q: 'Which responsibility would you most want in a job?', a: [
          a('🛡️', 'Standing up for people who cannot speak for themselves', 'L', null, 'Public defender or advocate'),
          a('🖧', 'Keeping important systems and data running safely', 'T', null, 'IT or cybersecurity specialist'),
          a('🔭', 'Discovering something no one has found before', 'S', null, 'Research scientist'),
          a('🩺', 'Being responsible for someone\'s health', 'M', null, 'Physician or nurse practitioner'),
        ] },
        { dept: 'T', q: 'A hospital wants to use AI to read X-rays. What role do you take?', a: [
          a('🧠', 'Train and test the AI model', 'T', null, 'Machine learning engineer'),
          a('🩻', 'Be the doctor who double-checks its work', 'M', null, 'Radiologist'),
          a('⚖️', 'Make sure it treats every patient fairly and follows privacy law', 'L', 'M', 'Health law and ethics'),
          a('📉', 'Find out why the AI makes mistakes on some images', 'S', 'T', 'Data scientist'),
        ] },
        { dept: 'S', q: 'In a lab, which part do you enjoy most?', a: [
          a('💡', 'Forming a hypothesis and designing the experiment', 'S'),
          a('🔧', 'Building and setting up the equipment', 'E'),
          a('📈', 'Analyzing the results with code and graphs', 'T', 'S'),
          a('🧑‍⚕️', 'Making sure the study volunteers stay healthy and safe', 'M', 'L'),
        ] },
        { dept: 'M', q: 'A friend is struggling with anxiety. Which response feels most like you?', a: [
          a('🫂', 'Listen, support them, and help them find a counselor', 'M', null, 'Psychologist or counselor'),
          a('📚', 'Look into what science says about stress and sleep', 'S', 'M', 'Neuroscientist'),
          a('📱', 'Build a mood-tracking app with privacy built in', 'T', null, 'App developer'),
          a('🏫', 'Learn what support students have a right to at school', 'L', null, 'Education lawyer or advocate'),
        ] },
        { dept: 'E', q: 'Which summer opportunity would you apply for?', a: [
          a('🛩️', 'An engineering camp where you build drones', 'E'),
          a('👩‍💻', 'A coding bootcamp or hackathon', 'T'),
          a('🏥', 'A hospital volunteer program', 'M'),
          a('🌐', 'A youth court or Model UN program', 'L'),
        ] },
        { dept: 'L', q: 'A new AI tool can write essays. How would you help your school handle it?', a: [
          a('📝', 'Write a fair policy on when it can be used', 'L', null, 'Education policy maker'),
          a('🧪', 'Test how the AI works and where it gets things wrong', 'T', null, 'AI engineer'),
          a('📊', 'Run a study on whether it helps students learn', 'S', null, 'Education researcher'),
          a('♿', 'Design a version that supports students with disabilities', 'E', 'M', 'Assistive technology engineer'),
        ] },
        { dept: 'T', q: 'Which future workplace excites you most?', a: [
          a('🚀', 'A tech startup building new apps or games', 'T'),
          a('⚖️', 'A law firm, courthouse, or government office', 'L'),
          a('🏥', 'A hospital or community clinic', 'M'),
          a('🏭', 'A design studio or factory floor', 'E'),
        ] },
        { dept: 'S', q: 'Which big question would you want to spend a career on?', a: [
          a('🌌', 'What is the universe made of, and how does life work?', 'S', null, 'Physicist or biologist'),
          a('💊', 'How can we cure diseases?', 'M', 'S', 'Medical researcher or doctor'),
          a('🏙️', 'How do we build cities that work for everyone?', 'E', 'L', 'Civil engineer or urban planner'),
          a('🔐', 'How can technology make life better and safer?', 'T', null, 'Computer scientist'),
        ] },
      ],
    },
  };

  /* ---------- Careers (d = departments it belongs to) ---------- */
  const CAREERS = [
    { n: 'Doctor', d: ['M'], kid: 'Helps people feel better when they are sick or hurt.', teen: 'Diagnoses and treats illness and injury.', path: 'Biology and chemistry now, a science degree, then medical school and residency.' },
    { n: 'Nurse', d: ['M'], kid: 'Takes care of patients in hospitals and clinics.', teen: 'Cares for patients, gives medicine, and supports families.', path: 'Health science classes, then a nursing degree (2–4 years) and a licensing exam.' },
    { n: 'Veterinarian', d: ['M'], kid: 'A doctor for animals, from puppies to elephants.', teen: 'Diagnoses and treats animals of every kind.', path: 'Biology and animal science, a science degree, then veterinary school.' },
    { n: 'Physical Therapist', d: ['M'], kid: 'Helps people get strong and move again after an injury.', teen: 'Uses exercise and movement to help people recover.', path: 'Anatomy and PE, a kinesiology or biology degree, then a doctorate in physical therapy.' },
    { n: 'Civil Engineer', d: ['E'], kid: 'Designs bridges, roads, and buildings that keep people safe.', teen: 'Designs the bridges, roads, and water systems a city runs on.', path: 'Math and physics, then a civil engineering degree.' },
    { n: 'Mechanical Engineer', d: ['E'], kid: 'Invents and builds machines, from bikes to roller coasters.', teen: 'Designs engines, machines, and moving systems.', path: 'Physics, calculus, and shop or robotics, then a mechanical engineering degree.' },
    { n: 'Aerospace Engineer', d: ['E'], kid: 'Builds airplanes and rockets that fly into space.', teen: 'Designs aircraft, satellites, and spacecraft.', path: 'Physics and calculus, then an aerospace or mechanical engineering degree.' },
    { n: 'Lawyer', d: ['L'], kid: 'Helps people understand the rules and stands up for them.', teen: 'Advises clients and argues cases in and out of court.', path: 'Debate, history, and writing, any bachelor\'s degree, then law school and the bar exam.' },
    { n: 'Judge', d: ['L'], kid: 'Listens to both sides and decides what is fair.', teen: 'Oversees trials and makes decisions based on the law.', path: 'Law school, years of experience as a lawyer, then election or appointment.' },
    { n: 'Detective', d: ['L'], kid: 'Follows clues to solve mysteries.', teen: 'Investigates crimes and gathers evidence.', path: 'Criminal justice classes, police academy or a criminology degree, then investigative experience.' },
    { n: 'Mediator', d: ['L'], kid: 'Helps people who disagree find a fair solution together.', teen: 'Helps people and groups resolve disputes without going to court.', path: 'Psychology, communication, or law degree, plus mediation training.' },
    { n: 'Software Developer', d: ['T'], kid: 'Writes the code that makes apps and websites work.', teen: 'Designs and builds apps, websites, and software.', path: 'AP Computer Science, coding projects, then a computer science degree or bootcamp.' },
    { n: 'Game Designer', d: ['T'], kid: 'Dreams up video games and makes them real.', teen: 'Creates the rules, levels, and stories of video games.', path: 'Coding and art classes, game jams, then a game design or computer science degree.' },
    { n: 'Cybersecurity Expert', d: ['T'], kid: 'Protects computers from hackers, like a digital superhero.', teen: 'Protects computer systems and data from attacks.', path: 'Computer science and networking, capture-the-flag contests, then a cybersecurity degree.' },
    { n: 'Marine Biologist', d: ['S'], kid: 'Studies ocean animals like whales, sharks, and coral.', teen: 'Researches ocean life and ecosystems.', path: 'Biology and chemistry, then a marine biology degree.' },
    { n: 'Astronomer', d: ['S'], kid: 'Studies stars, planets, and galaxies far away.', teen: 'Researches stars, planets, and the origins of the universe.', path: 'Physics and calculus, then a physics or astronomy degree and often a PhD.' },
    { n: 'Chemist', d: ['S'], kid: 'Mixes and tests materials to discover new things.', teen: 'Studies what substances are made of and how they react.', path: 'AP Chemistry, then a chemistry degree.' },
    { n: 'Meteorologist', d: ['S'], kid: 'Studies the weather and tells everyone if it will rain.', teen: 'Studies the atmosphere and forecasts weather.', path: 'Earth science, physics, and math, then a meteorology or atmospheric science degree.' },
    // Careers that mix two departments
    { n: 'Biomedical Engineer', d: ['M', 'E'], kid: 'Builds machines and tools that help doctors and patients.', teen: 'Designs medical devices like prosthetics and heart monitors.', path: 'Biology, physics, and calculus, then a biomedical engineering degree.' },
    { n: 'Epidemiologist', d: ['M', 'S'], kid: 'A disease detective who figures out how germs spread.', teen: 'Tracks and studies how diseases spread and how to stop them.', path: 'Biology and statistics, a science degree, then a master\'s in public health.' },
    { n: 'Health Informatics Specialist', d: ['M', 'T'], kid: 'Uses computers to help hospitals take better care of people.', teen: 'Builds and manages the technology and data hospitals rely on.', path: 'Computer science and biology, then a health informatics degree.' },
    { n: 'Patient Advocate', d: ['M', 'L'], kid: 'Makes sure every patient is treated fairly and kindly.', teen: 'Helps patients understand their rights and get the care they need.', path: 'Health science and social studies, then a degree in health administration, social work, or law.' },
    { n: 'Robotics Engineer', d: ['E', 'T'], kid: 'Builds and programs robots.', teen: 'Designs and programs robots for factories, hospitals, and space.', path: 'Robotics club, physics, and coding, then a robotics, mechanical, or electrical engineering degree.' },
    { n: 'Environmental Engineer', d: ['E', 'S'], kid: 'Invents ways to keep water and air clean.', teen: 'Designs systems that clean water, air, and soil.', path: 'Chemistry, biology, and math, then an environmental engineering degree.' },
    { n: 'Urban Planner', d: ['E', 'L'], kid: 'Plans neighborhoods with parks, schools, and safe streets.', teen: 'Plans how cities grow, balancing housing, transport, and fairness.', path: 'Geography, government, and math, then a planning or engineering degree.' },
    { n: 'Privacy Lawyer', d: ['L', 'T'], kid: 'Makes sure apps and websites keep people\'s information safe.', teen: 'Protects people\'s data and makes sure tech companies follow the law.', path: 'Computer science or government classes, a bachelor\'s degree, then law school.' },
    { n: 'Forensic Scientist', d: ['L', 'S'], kid: 'Uses science clues to help solve crimes.', teen: 'Analyzes evidence like DNA and fingerprints for investigations.', path: 'Biology and chemistry, then a forensic science or chemistry degree.' },
    { n: 'Data Scientist', d: ['T', 'S'], kid: 'Finds secrets hidden in numbers and charts.', teen: 'Uses code and statistics to discover patterns in data.', path: 'AP Statistics and computer science, then a data science, math, or computer science degree.' },
  ];

  /* ---------- Explore next steps, per department and level ---------- */
  const EXPLORE = {
    M: {
      elementary: ['Play doctor or vet with your stuffed animals', 'Learn the bones of the body with a fun song', 'Ask the school nurse what a normal day is like'],
      middle: ['Take a first aid or CPR class for kids', 'Join a science fair with a health question', 'Read about how vaccines were invented'],
      high: ['Volunteer at a hospital, clinic, or nursing home', 'Take Anatomy, AP Biology, or AP Chemistry', 'Look into HOSA (Future Health Professionals) and EMT courses'],
    },
    E: {
      elementary: ['Build towers and bridges from blocks or LEGO', 'Make a paper airplane contest at home', 'Take apart an old toy (with a grown-up) to see inside'],
      middle: ['Join a robotics or LEGO League team', 'Try an egg-drop or bridge-building challenge', 'Learn to use a 3D modeling app like Tinkercad'],
      high: ['Join FIRST Robotics or an engineering club', 'Take physics, calculus, and Principles of Engineering', 'Look into engineering summer camps at local colleges'],
    },
    L: {
      elementary: ['Make fair rules for a family game night', 'Read picture books about people who fought for fairness', 'Try being the "judge" in a pretend trial with friends'],
      middle: ['Join debate, student council, or mock trial', 'Visit your city council or a courthouse', 'Write a letter to a leader about something you care about'],
      high: ['Join Mock Trial, Model UN, or speech and debate', 'Take AP Government, history, and writing courses', 'Look into youth court and legal internships'],
    },
    T: {
      elementary: ['Make a simple game in ScratchJr or Scratch', 'Play coding puzzle games like Code.org', 'Draw a plan for a robot you would invent'],
      middle: ['Build games and animations in Scratch', 'Try a beginner Python or web design course', 'Join a coding club or Hour of Code'],
      high: ['Take AP Computer Science A or Principles', 'Enter a hackathon or CyberPatriot', 'Build a personal project: an app, website, or game'],
    },
    S: {
      elementary: ['Start a nature journal of bugs, birds, and leaves', 'Try kitchen experiments like baking-soda volcanoes', 'Look at the Moon and stars with a grown-up'],
      middle: ['Enter a science fair with your own question', 'Join a nature, astronomy, or science club', 'Try citizen science projects online'],
      high: ['Take AP Biology, Chemistry, Physics, or Environmental Science', 'Look into research programs and science olympiad', 'Email a local professor about lab volunteering'],
    },
  };

  /* ---------- State ---------- */
  let level = null;      // 'elementary' | 'middle' | 'high'
  let answers = [];      // index of chosen answer for each question
  let index = 0;

  const el = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content; };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let firstRender = true;
  const render = (html, focusSelector) => {
    app.replaceChildren(el(html));
    if (firstRender) { firstRender = false; return; } // no jump or focus grab on page load
    const target = app.querySelector(focusSelector || 'h2');
    if (target) { target.setAttribute('tabindex', '-1'); target.focus({ preventScroll: true }); }
    app.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };

  /* ---------- Accounts: saving results ---------- */
  const account = window.MeltsAccount || null;
  const loggedIn = () => Boolean(account && account.isLoggedIn());
  const PENDING_KEY = "melts-pending-quiz";
  const ASKED_KEY = "melts-quiz-login-asked";
  let savedNotice = "";

  function stashPending(result) {
    try { sessionStorage.setItem(PENDING_KEY, JSON.stringify(result)); } catch (error) { /* ignore */ }
  }
  function takePending() {
    try {
      const raw = sessionStorage.getItem(PENDING_KEY);
      sessionStorage.removeItem(PENDING_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (error) { return null; }
  }

  function askToLogIn() {
    if (!account || loggedIn()) return;
    try {
      if (sessionStorage.getItem(ASKED_KEY)) return;
      sessionStorage.setItem(ASKED_KEY, "1");
    } catch (error) { /* ignore */ }
    account.showLoginPrompt({
      icon: "\u{1F4BE}",
      title: "Log in to save your results?",
      text: "Log in or sign up to keep your quiz results and career matches in your MELTS account. Or just take the quiz without saving.",
      skip: "Continue without saving"
    });
  }

  async function saveResult(result, statusEl) {
    if (!loggedIn()) return;
    try {
      await account.saveQuizResult(result);
      if (statusEl) statusEl.innerHTML = "\u2705 Saved to your account. You can see it on your <a href=\"" + (window.MELTS_ACCOUNT && window.MELTS_ACCOUNT.dashboardUrl || "#") + "\">dashboard</a>.";
    } catch (error) {
      if (statusEl) statusEl.textContent = "Sorry, your results could not be saved right now.";
    }
  }

  /* ---------- Screens ---------- */
  function showStart() {
    level = null;
    render(`
      <div class="quiz-card quiz-start">
        <p class="eyebrow">MELTS career quiz</p>
        <h2>Discover careers that match you</h2>
        <p class="quiz-lead">Answer a few fun questions about what you enjoy. We'll show you which MELTS field fits you best, plus real careers you might love. There are no right or wrong answers.</p>
        <p class="quiz-choose">First, pick your grade level:</p>
        <div class="level-grid">
          ${Object.entries(LEVELS).map(([key, lv]) => `
            <button type="button" class="level-card" data-level="${key}">
              <span class="level-icon" aria-hidden="true">${lv.icon}</span>
              <strong>${lv.label}</strong>
              <span>${lv.grades}</span>
              <span class="level-count">${lv.questions.length} questions</span>
            </button>`).join('')}
        </div>
        <p class="quiz-privacy">🔒 We don't ask for your name. Your results are only saved if you are logged in.</p>
      </div>`);
    if (savedNotice) {
      const notice = document.createElement("p");
      notice.className = "quiz-saved-notice";
      notice.setAttribute("role", "status");
      notice.textContent = savedNotice;
      app.querySelector(".quiz-start").prepend(notice);
      savedNotice = "";
    }
    app.querySelectorAll('[data-level]').forEach((button) => button.addEventListener('click', () => {
      level = button.dataset.level;
      answers = new Array(LEVELS[level].questions.length).fill(null);
      index = 0;
      showQuestion();
    }));
  }

  function showQuestion() {
    const lv = LEVELS[level];
    const question = lv.questions[index];
    const total = lv.questions.length;
    const answered = answers.filter((v) => v !== null).length;
    const isLast = index === total - 1;
    render(`
      <div class="quiz-card quiz-question level-${level}">
        <div class="quiz-progress" role="progressbar" aria-label="Quiz progress" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${answered}">
          <span style="width:${(answered / total) * 100}%"></span>
        </div>
        <p class="quiz-step">Question ${index + 1} of ${total} · ${lv.label}</p>
        ${index === 0 ? `<p class="quiz-lead quiz-intro">${esc(lv.intro)}</p>` : ''}
        <fieldset>
          <legend><h2>${esc(question.q)}</h2></legend>
          <div class="answer-grid">
            ${question.a.map((ans, i) => `
              <label class="answer-card${answers[index] === i ? ' is-selected' : ''}">
                <input type="radio" name="answer" value="${i}" ${answers[index] === i ? 'checked' : ''}>
                <span class="answer-emoji" aria-hidden="true">${ans.e}</span>
                <span class="answer-text">${esc(ans.t)}${ans.h ? `<small>${esc(ans.h)}</small>` : ''}</span>
              </label>`).join('')}
          </div>
        </fieldset>
        <div class="quiz-nav">
          <button type="button" class="button button-secondary" data-prev>${index === 0 ? '← Change level' : '← Previous'}</button>
          <button type="button" class="button button-primary" data-next ${answers[index] === null ? 'disabled' : ''}>${isLast ? 'Review answers →' : 'Next →'}</button>
        </div>
      </div>`);

    const next = app.querySelector('[data-next]');
    app.querySelectorAll('input[name="answer"]').forEach((input) => input.addEventListener('change', () => {
      answers[index] = Number(input.value);
      app.querySelectorAll('.answer-card').forEach((card) => card.classList.toggle('is-selected', card.contains(input)));
      next.disabled = false;
      const done = answers.filter((v) => v !== null).length;
      const bar = app.querySelector('.quiz-progress');
      bar.setAttribute('aria-valuenow', done);
      bar.firstElementChild.style.width = `${(done / total) * 100}%`;
    }));
    app.querySelector('[data-prev]').addEventListener('click', () => {
      if (index === 0) showStart(); else { index -= 1; showQuestion(); }
    });
    next.addEventListener('click', () => {
      if (answers[index] === null) return;
      if (isLast) showReview(); else { index += 1; showQuestion(); }
    });
  }

  function showReview() {
    const lv = LEVELS[level];
    render(`
      <div class="quiz-card quiz-review">
        <div class="quiz-progress" aria-hidden="true"><span style="width:100%"></span></div>
        <p class="eyebrow">almost done</p>
        <h2>Review your answers</h2>
        <p class="quiz-lead">Want to change anything? Tap "Change" next to a question. When you're happy, see your results.</p>
        <ol class="review-list">
          ${lv.questions.map((question, i) => {
            const ans = question.a[answers[i]];
            return `<li>
              <div><span class="review-q">${esc(question.q)}</span>
              <span class="review-a"><span aria-hidden="true">${ans.e}</span> ${esc(ans.t)}</span></div>
              <button type="button" class="review-change" data-goto="${i}">Change<span class="visually-hidden"> answer to question ${i + 1}</span></button>
            </li>`;
          }).join('')}
        </ol>
        <div class="quiz-nav">
          <button type="button" class="button button-secondary" data-back>← Back</button>
          <button type="button" class="button button-primary" data-finish>See my results ✨</button>
        </div>
      </div>`);
    app.querySelectorAll('[data-goto]').forEach((button) => button.addEventListener('click', () => {
      index = Number(button.dataset.goto); showQuestion();
    }));
    app.querySelector('[data-back]').addEventListener('click', () => { index = lv.questions.length - 1; showQuestion(); });
    app.querySelector('[data-finish]').addEventListener('click', showResults);
  }

  /* ---------- Scoring ---------- */
  function score() {
    const totals = { M: 0, E: 0, L: 0, T: 0, S: 0 };
    const picks = { M: [], E: [], L: [], T: [], S: [] }; // answers that gave each department its main points
    LEVELS[level].questions.forEach((question, i) => {
      const ans = question.a[answers[i]];
      totals[ans.p] += 2;
      picks[ans.p].push(ans.t);
      if (ans.x) totals[ans.x] += 1;
    });
    // Ties keep the MELTS order, so the result is always the same for the same answers.
    const ranked = [...ORDER].sort((x, y) => totals[y] - totals[x]);
    return { totals, picks, ranked };
  }

  function pickCareers(top, second) {
    const has = (career, d) => career.d.includes(d);
    const mixed = CAREERS.filter((c) => c.d.length === 2 && has(c, top) && has(c, second));
    const topOnly = CAREERS.filter((c) => c.d.length === 1 && has(c, top));
    const secondOnly = CAREERS.filter((c) => c.d.length === 1 && has(c, second));
    const topMixed = CAREERS.filter((c) => c.d.length === 2 && has(c, top) && !has(c, second));
    return [...mixed.slice(0, 1), ...topOnly.slice(0, 2), ...secondOnly.slice(0, 1), ...topMixed.slice(0, 1)].slice(0, 5);
  }

  function quoteList(items) {
    const q = items.map((t) => `“${esc(t)}”`);
    return q.length > 1 ? `${q.slice(0, -1).join(', ')} and ${q[q.length - 1]}` : q[0];
  }

  function showResults() {
    const lv = LEVELS[level];
    const { totals, picks, ranked } = score();
    const [top, second] = ranked;
    const T = DEPTS[top];
    const S2 = DEPTS[second];
    const tied = totals[top] === totals[second];
    const max = Math.max(...Object.values(totals), 1);
    const careers = pickCareers(top, second);
    const describe = (c) => (level === 'elementary' ? c.kid : c.teen);

    const why = [
      picks[top].length
        ? `You chose ${quoteList(picks[top].slice(0, 2))}. Answers like these show ${T.why}, which is at the heart of ${T.name}.`
        : `Your answers show ${T.why}, which is at the heart of ${T.name}.`,
      picks[second].length
        ? `You also picked ${quoteList(picks[second].slice(0, 1))}, which points to ${S2.name}: ${S2.why}.`
        : `You also showed interest in ${S2.name}: ${S2.why}.`,
      'That is why your matches include careers that mix both fields.',
    ].join(' ');

    render(`
      <div class="quiz-results" style="--top:${T.color};--second:${S2.color}">
        <div class="quiz-card result-hero">
          <p class="eyebrow">your MELTS match</p>
          <div class="result-icon" aria-hidden="true">${T.icon}</div>
          <h2>${tied ? `${T.name} and ${S2.name}` : T.name}</h2>
          <p class="quiz-lead">${tied ? `You matched ${T.name} and ${S2.name} equally. That's a great mix!` : `Your answers fit ${T.name} the most.`}</p>
          <p class="result-second"><strong>Your other interests:</strong> <span class="dept-chip" style="--dept:${S2.color}">${S2.icon} ${S2.name}</span></p>
        </div>

        <div class="quiz-card">
          <h3>Your score breakdown</h3>
          <ul class="score-chart" aria-label="Points for each MELTS department">
            ${ranked.map((d) => `
              <li title="${DEPTS[d].name}: ${totals[d]} points">
                <span class="score-label">${DEPTS[d].icon} ${DEPTS[d].name}</span>
                <span class="score-track"><span class="score-bar" style="--dept:${DEPTS[d].color};width:${(totals[d] / max) * 100}%"></span></span>
                <span class="score-value">${totals[d]} ${totals[d] === 1 ? 'pt' : 'pts'}</span>
              </li>`).join('')}
          </ul>
          <details class="how-scoring">
            <summary>How is this scored?</summary>
            <p>Every answer is linked to a MELTS department and gives it <strong>2 points</strong>. Some answers mix two fields, so they also give <strong>1 point</strong> to a second department. Your match is the department with the most points. Each department had the same number of questions (${lv.questions.length / 5} each).</p>
          </details>
        </div>

        <div class="quiz-card">
          <h3>Your career matches</h3>
          <div class="career-grid">
            ${careers.map((c) => `
              <article class="career-card">
                <div class="career-depts">${c.d.map((d) => `<span class="dept-chip" style="--dept:${DEPTS[d].color}">${DEPTS[d].name}</span>`).join('')}</div>
                <h4>${esc(c.n)}</h4>
                <p>${esc(describe(c))}</p>
                ${level === 'high' ? `<p class="career-path"><strong>Pathway:</strong> ${esc(c.path)}</p>` : ''}
              </article>`).join('')}
          </div>
        </div>

        <div class="quiz-card">
          <h3>Why these careers?</h3>
          <p>${why}</p>
        </div>

        <div class="quiz-card">
          <h3>Explore your future</h3>
          <div class="explore-grid">
            ${[top, second].map((d) => `
              <div class="explore-col" style="--dept:${DEPTS[d].color}">
                <h4>${DEPTS[d].icon} ${DEPTS[d].name}</h4>
                <ul>${EXPLORE[d][level].map((item) => `<li>${esc(item)}</li>`).join('')}</ul>
                <a class="text-link" href="${divisionUrl}${DEPTS[d].slug}">Visit MELTS ${DEPTS[d].name} <span aria-hidden="true">→</span></a>
              </div>`).join('')}
          </div>
          <p class="quiz-note">🌟 These are ideas to explore, not limits. Lots of people mix several fields, and your interests can grow and change. Every MELTS field is open to you!</p>
        </div>

        <p class="quiz-save-status" data-save-status role="status">${loggedIn()
          ? "Saving your results\u2026"
          : "\u{1F4BE} Want to keep these results? <button type=\"button\" class=\"quiz-save-login\" data-save-login>Log in to save them</button>"}</p>

        <div class="quiz-nav quiz-nav-center">
          <button type="button" class="button button-secondary" data-review>Review my answers</button>
          <button type="button" class="button button-secondary" data-restart>Take it again</button>
          <button type="button" class="button button-primary" data-change>Try another grade level</button>
        </div>
      </div>`);
    const result = {
      level,
      top: T.name,
      second: S2.name,
      scores: Object.fromEntries(ORDER.map((d) => [DEPTS[d].name, totals[d]])),
      careers: careers.map((c) => c.n)
    };
    const statusEl = app.querySelector("[data-save-status]");
    if (loggedIn()) {
      saveResult(result, statusEl);
    } else {
      stashPending(result);
      const loginButton = app.querySelector("[data-save-login]");
      if (loginButton) loginButton.addEventListener("click", () => account && account.showLoginPrompt({
        icon: "\u{1F4BE}",
        title: "Save your quiz results",
        text: "Log in or sign up and we\u2019ll save these results to your MELTS account.",
        skip: "Not now"
      }));
    }
    app.querySelector('[data-review]').addEventListener('click', showReview);
    app.querySelector('[data-restart]').addEventListener('click', () => {
      answers = new Array(lv.questions.length).fill(null); index = 0; showQuestion();
    });
    app.querySelector('[data-change]').addEventListener('click', showStart);
  }

  // Came back after logging in with results waiting? Save them now.
  const pending = takePending();
  if (pending && loggedIn()) {
    account.saveQuizResult(pending).then(() => {
      const notice = app.querySelector(".quiz-saved-notice");
      if (notice) notice.textContent = "\u2705 Your last quiz results (" + pending.top + ") were saved to your account.";
    }).catch(() => {});
    savedNotice = "Saving your last quiz results\u2026";
  } else if (pending) {
    stashPending(pending);
  }

  showStart();
  askToLogIn(); // ask right when the quiz opens (once per visit)
})();
