"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Image from "next/image";

const useDevApiProxy = process.env.NODE_ENV==="development"&&process.env.NEXT_PUBLIC_API_URL==="http://localhost:3000";
const isProduction = process.env.NODE_ENV==="production";
const API = useDevApiProxy||isProduction?"":(process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/,"");
const apiConfigured = Boolean(API)||useDevApiProxy||isProduction;
const REGIONAL_FORMATS=[
  {value:"en-US",label:"English · US"},
  {value:"en-GB",label:"English · UK"},
  {value:"bn-BD",label:"বাংলা · বাংলাদেশ"},
  {value:"es-ES",label:"Español · España"},
  {value:"fr-FR",label:"Français · France"},
  {value:"ja-JP",label:"日本語 · 日本"}
];
type User = { id:number; full_name:string; email:string; role:string; email_verified?:boolean; auth_provider?:"environment" };
type Row = Record<string, any>;
type BackendHealth = {status:string;app:string;database:string;version:string};
type SkillRatings = { id:number; player_id:number; serve:number; forehand:number; backhand:number; footwork:number; updated_at:string };
type PlayerSelfAssessment = { id:number; player_id:number; strengths:string; improvements:string; updated_at:string };
type PlayerPerformance = {
  player:{id:number;full_name:string;category:string};
  match_results:{
    matches_played:number;
    wins:number;
    losses:number;
    win_rate:number;
    points_scored:number;
    points_conceded:number;
    average_points_scored:number;
    average_points_conceded:number;
  };
  skill_ratings:SkillRatings|null;
  self_assessment:PlayerSelfAssessment|null;
};
type SkillRatingDraft = {serve:string;forehand:string;backhand:string;footwork:string};
type FixtureRow = {id:number;round_number:number;match_number:number;player_a:string;player_b:string;status:string;score_a:number|null;score_b:number|null;winner:string};
type TournamentFixtures = {tournament_id:number;fixture_format:string;seed_order:{seed:number;player_id:number;player_name:string}[];fixtures:FixtureRow[];can_regenerate:boolean;seeding_engine:string};
class SessionExpiredError extends Error {}
const FEATURE_SCENES:Record<string,{kicker:string;headline:string;copy:string}>={
  Players:{kicker:"PLAYERS",headline:"Find your people.",copy:"Browse player profiles from your club and community."},
  Tournaments:{kicker:"TOURNAMENTS",headline:"Find your next event.",copy:"See upcoming competitions, venues, and registration details."},
  "Live Arena":{kicker:"LIVE SCORES",headline:"Follow the match.",copy:"See live scores and recent results from your station."},
  Calendar:{kicker:"CALENDAR",headline:"Plan your season.",copy:"Keep club dates and competitions together."},
  Rankings:{kicker:"RANKINGS",headline:"See where you stand.",copy:"View standings calculated from recorded match results."},
  Matches:{kicker:"MATCH RESULTS",headline:"Every score in one place.",copy:"Review scheduled, live, and completed matches."},
  Performance:{kicker:"PLAYER PROGRESS",headline:"Track your progress.",copy:"Review match results, skill ratings, and your practice notes."},
  Insights:{kicker:"STATION INSIGHTS",headline:"Understand the season.",copy:"Compare standings and activity using saved station results."},
  Manage:{kicker:"STATION SETTINGS",headline:"Keep the club organised.",copy:"Manage competitions and station settings."},
  "Account Security":{kicker:"ACCOUNT SECURITY",headline:"Protect your account.",copy:"Administrator access is managed through private API settings."},
  "Player Settings":{kicker:"YOUR PROFILE",headline:"Your profile, your details.",copy:"Update your player information and profile photo."}
};

export default function Home() {
  const [section,setSection] = useState("Overview");
  const [user,setUser] = useState<User|null>(null);
  const [token,setToken] = useState("");
  const [authMode,setAuthMode] = useState<"login"|"register"|"forgot">("login");
  const [authRole,setAuthRole] = useState<"player"|"admin">("player");
  const [authOpen,setAuthOpen] = useState(false);
  const [authBusy,setAuthBusy] = useState(false);
  const [mobileMenuOpen,setMobileMenuOpen] = useState(false);
  const [moreNavOpen,setMoreNavOpen] = useState(false);
  const [authMessage,setAuthMessage] = useState("");
  const [verificationUrl,setVerificationUrl] = useState("");
  const [profileSaving,setProfileSaving] = useState(false);
  const [profileError,setProfileError] = useState("");
  const [passwordDraft,setPasswordDraft] = useState({current_password:"",new_password:""});
  const [passwordSaving,setPasswordSaving] = useState(false);
  const [rememberMe,setRememberMe] = useState(false);
  const [showPassword,setShowPassword] = useState(false);
  const [notice,setNotice] = useState("");
  const [email,setEmail] = useState("");
  const [password,setPassword] = useState("");
  const [name,setName] = useState("");
  const [terms,setTerms] = useState(false);
  const [profile,setProfile] = useState({full_name:"",phone:"",date_of_birth:"",gender:"",playing_hand:"",category:"Open",club:"",district:""});
  const [players,setPlayers] = useState<Row[]>([]);
  const [tournaments,setTournaments] = useState<Row[]>([]);
  const [events,setEvents] = useState<Row[]>([]);
  const [rankings,setRankings] = useState<Row[]>([]);
  const [matches,setMatches] = useState<Row[]>([]);
  const [search,setSearch] = useState("");
  const [form,setForm] = useState({name:"",category:"Singles",fixture_format:"single_elimination",age_group:"Open",venue:"",start_date:"",end_date:"",status:"Upcoming",description:""});
  const [eventForm,setEventForm] = useState({title:"",event_type:"Tournament",event_date:"",venue:"",description:""});
  const [playerForm,setPlayerForm] = useState({full_name:"",email:"",phone:"",gender:"",playing_hand:"",category:"Open",club:"",district:"",achievements:""});
  const [matchForm,setMatchForm] = useState({tournament_id:"",category:"Singles",player_a:"",player_b:"",score_a:"0",score_b:"0",match_date:"",status:"Scheduled"});
  const [points,setPoints] = useState("10");
  const [month,setMonth] = useState(new Date());
  const [liveUpdatedAt,setLiveUpdatedAt] = useState<number|null>(null);
  const [liveError,setLiveError] = useState("");
  const [liveRefreshRequest,setLiveRefreshRequest] = useState(0);
  const [performance,setPerformance] = useState<PlayerPerformance|null>(null);
  const [performanceError,setPerformanceError] = useState("");
  const [selectedPerformancePlayer,setSelectedPerformancePlayer] = useState("");
  const [skillDraft,setSkillDraft] = useState<SkillRatingDraft>({serve:"",forehand:"",backhand:"",footwork:""});
  const [selfAssessmentDraft,setSelfAssessmentDraft] = useState({strengths:"",improvements:""});
  const [tournamentFixtures,setTournamentFixtures] = useState<Record<number,TournamentFixtures>>({});
  const [openedFixtureTournament,setOpenedFixtureTournament] = useState<number|null>(null);
  const [fixtureBusy,setFixtureBusy] = useState<number|null>(null);
  const [profilePhotoUrl,setProfilePhotoUrl] = useState("");
  const [profilePhotoError,setProfilePhotoError] = useState("");
  const [photoReload,setPhotoReload] = useState(0);
  const profilePhotoInput = useRef<HTMLInputElement>(null);
  const [apiError,setApiError] = useState("");
  const [backendHealth,setBackendHealth] = useState<BackendHealth|null>(null);
  const [authReady,setAuthReady] = useState(false);
  const [locale,setLocale] = useState("en-US");
  const [localeReady,setLocaleReady] = useState(false);

  const headers = useMemo<Record<string,string>>(
    ()=>{
      const result:Record<string,string>={"Content-Type":"application/json"};
      if(token) result.Authorization=`Bearer ${token}`;
      return result;
    },
    [token]
  );

  function handleExpiredSession() {
    const expiredRole = user?.role === "admin" ? "admin" : "player";
    localStorage.removeItem("tts_token");
    localStorage.removeItem("tts_user");
    sessionStorage.removeItem("tts_token");
    sessionStorage.removeItem("tts_user");
    setToken("");
    setUser(null);
    setSection("Overview");
    setAuthMode("login");
    setAuthRole(expiredRole);
    setAuthMessage(`Your ${expiredRole} session expired. Please sign in again.`);
    setPassword("");
    setShowPassword(false);
    setAuthOpen(true);
    setNotice("");
    setApiError("");
  }

  async function loadAll(t=token) {
    if(!apiConfigured){
      setBackendHealth(null);
      setApiError("Backend URL is not configured. Set NEXT_PUBLIC_API_URL before building the production frontend.");
      return;
    }
    const h:Record<string,string> = t ? {Authorization:`Bearer ${t}`} : {};
    const paths=["players","tournaments","events","rankings","matches","ranking-rule","health"];
    try{
      const results=await Promise.all(paths.map(async path=>{
        const response=await fetch(`${API}/api/${path}`,{headers:h,cache:"no-store"});
        if(response.status===401&&t) throw new SessionExpiredError();
        if(!response.ok) throw new Error(`${path} request failed (HTTP ${response.status}).`);
        return response.json();
      }));
      setPlayers(results[0]);setTournaments(results[1]);setEvents(results[2]);setRankings(results[3]);setMatches(results[4]);
      if(results[5]?.points_per_win!==undefined)setPoints(String(results[5].points_per_win));
      setBackendHealth(results[6]);
      setApiError("");
    }catch(error){
      if(error instanceof SessionExpiredError){
        handleExpiredSession();
        return;
      }
      setBackendHealth(null);
      setApiError(error instanceof Error?`Station data could not be refreshed: ${error.message}`:"Station data could not be refreshed.");
    }
  }
  useEffect(()=>{
    try{
      setRememberMe(localStorage.getItem("tts_remember")==="true");
      const t=localStorage.getItem("tts_token")||sessionStorage.getItem("tts_token");
      const u=localStorage.getItem("tts_user")||sessionStorage.getItem("tts_user");
      if(t&&u){
        const savedUser=JSON.parse(u);
        if(savedUser&&typeof savedUser.full_name==="string"&&["player","admin"].includes(savedUser.role)){
          setToken(t);setUser(savedUser);
        }else throw new Error("Invalid saved session");
      }
    }catch{
      try{localStorage.removeItem("tts_token");localStorage.removeItem("tts_user");}catch{}
      try{sessionStorage.removeItem("tts_token");sessionStorage.removeItem("tts_user");}catch{}
    }
    setAuthReady(true);
  },[]);
  useEffect(()=>{
    if(!mobileMenuOpen) return;
    const previousOverflow=document.body.style.overflow;
    const closeOnEscape=(event:KeyboardEvent)=>{if(event.key==="Escape")setMobileMenuOpen(false)};
    document.body.style.overflow="hidden";
    window.addEventListener("keydown",closeOnEscape);
    return ()=>{
      document.body.style.overflow=previousOverflow;
      window.removeEventListener("keydown",closeOnEscape);
    };
  },[mobileMenuOpen]);
  useEffect(()=>{
    if(!authOpen)return;
    const dialog=document.querySelector<HTMLElement>(".auth-modal");
    const previousFocus=document.activeElement instanceof HTMLElement?document.activeElement:null;
    const previousOverflow=document.body.style.overflow;
    document.body.style.overflow="hidden";
    const focusable=()=>dialog?.querySelectorAll<HTMLElement>('button:not([disabled]),input:not([disabled]),a[href]')||[];
    focusable()[0]?.focus();
    const handleKeys=(event:KeyboardEvent)=>{
      if(event.key==="Escape"){setAuthOpen(false);return;}
      if(event.key!=="Tab"||!dialog)return;
      const items=focusable();
      if(!items.length)return;
      if(event.shiftKey&&document.activeElement===items[0]){event.preventDefault();items[items.length-1].focus();}
      else if(!event.shiftKey&&document.activeElement===items[items.length-1]){event.preventDefault();items[0].focus();}
    };
    document.addEventListener("keydown",handleKeys);
    return ()=>{document.removeEventListener("keydown",handleKeys);document.body.style.overflow=previousOverflow;previousFocus?.focus();};
  },[authOpen]);
  useEffect(()=>{if(authReady)void loadAll(token)},[authReady,token]);
  useEffect(()=>{
    if(section!=="Player Settings"||!token||user?.role!=="player")return;
    let active=true;
    setProfileError("");
    void fetch(`${API}/api/player/profile`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store"})
      .then(async response=>{const data=await response.json();if(!response.ok)throw new Error(data.detail||"Profile could not be loaded.");return data;})
      .then(data=>{if(active)setProfile({full_name:data.full_name||"",phone:data.phone||"",date_of_birth:data.date_of_birth||"",gender:data.gender||"",playing_hand:data.playing_hand||"",category:data.category||"Open",club:data.club||"",district:data.district||""});})
      .catch(error=>{if(active)setProfileError(error instanceof Error?error.message:"Profile could not be loaded.");});
    return ()=>{active=false};
  },[section,token,user?.role]);
  useEffect(()=>{
    const saved=localStorage.getItem("tts_locale");
    const browserLanguage=navigator.language.split("-")[0].toLowerCase();
    const selection=REGIONAL_FORMATS.find(option=>option.value===saved)
      || REGIONAL_FORMATS.find(option=>option.value.toLowerCase().startsWith(`${browserLanguage}-`))
      || REGIONAL_FORMATS[0];
    setLocale(selection.value);
    setLocaleReady(true);
  },[]);
  useEffect(()=>{
    if(localeReady)localStorage.setItem("tts_locale",locale);
  },[locale,localeReady]);
  useEffect(()=>{
    if(section!=="Live Arena") return;
    let stopped=false;
    let timer:number|undefined;
    let controller:AbortController|undefined;

    const refresh=async()=>{
      if(stopped||document.hidden) return;
      const request=new AbortController();
      controller=request;
      try{
        if(!apiConfigured) throw new Error("Backend URL is not configured for this deployment.");
        const response=await fetch(`${API}/api/matches`,{cache:"no-store",signal:request.signal});
        if(!response.ok) throw new Error(`Live scores could not be loaded (HTTP ${response.status}).`);
        const data=await response.json();
        if(!Array.isArray(data)) throw new Error("The live match feed returned an unexpected response.");
        if(!stopped){
          setMatches(data);
          setLiveUpdatedAt(Date.now());
          setLiveError("");
        }
      }catch(error){
        if(!stopped&&!request.signal.aborted){
          setLiveError(error instanceof Error?error.message:"Live scores could not be loaded.");
        }
      }finally{
        if(!stopped&&!document.hidden){
          timer=window.setTimeout(refresh,3000);
        }
      }
    };

    const handleVisibilityChange=()=>{
      if(document.hidden){
        window.clearTimeout(timer);
        controller?.abort();
      }else{
        window.clearTimeout(timer);
        void refresh();
      }
    };

    document.addEventListener("visibilitychange",handleVisibilityChange);
    void refresh();
    return ()=>{
      stopped=true;
      window.clearTimeout(timer);
      controller?.abort();
      document.removeEventListener("visibilitychange",handleVisibilityChange);
    };
  },[section,liveRefreshRequest]);
  useEffect(()=>{
    if(section!=="Performance") return;
    let active=true;
    setPerformance(null);
    setPerformanceError("");
    if(!token){
      setPerformanceError("Sign in to view your player performance.");
      return ()=>{active=false};
    }
    if(!apiConfigured){
      setPerformanceError("Backend URL is not configured for this deployment.");
      return ()=>{active=false};
    }
    if(user?.role==="admin"&&!selectedPerformancePlayer){
      setPerformanceError("Select a player to view their performance.");
      return ()=>{active=false};
    }
    const query=user?.role==="admin"?`?player_id=${encodeURIComponent(selectedPerformancePlayer)}`:"";
    void (async()=>{
      try{
        const response=await fetch(`${API}/api/performance${query}`,{headers:{Authorization:`Bearer ${token}`},cache:"no-store"});
        const data=await response.json();
        if(!response.ok) throw new Error(data.detail||"Could not load player performance.");
        if(!active) return;
        const result=data as PlayerPerformance;
        setPerformance(result);
        setSkillDraft(result.skill_ratings?{
          serve:String(result.skill_ratings.serve),
          forehand:String(result.skill_ratings.forehand),
          backhand:String(result.skill_ratings.backhand),
          footwork:String(result.skill_ratings.footwork)
        }:{serve:"",forehand:"",backhand:"",footwork:""});
        setSelfAssessmentDraft(result.self_assessment?{
          strengths:result.self_assessment.strengths,
          improvements:result.self_assessment.improvements
        }:{strengths:"",improvements:""});
      }catch(error){
        if(active) setPerformanceError(error instanceof Error?error.message:"Could not load player performance.");
      }
    })();
    return ()=>{active=false};
  },[section,token,user?.role,selectedPerformancePlayer]);
  useEffect(()=>{
    let active=true;
    let objectUrl="";
    setProfilePhotoUrl("");
    setProfilePhotoError("");
    if(!token||user?.role!=="player") return ()=>{active=false};
    if(!apiConfigured){
      setProfilePhotoError("Backend URL is not configured for this deployment.");
      return ()=>{active=false};
    }
    void (async()=>{
      try{
        const response=await fetch(`${API}/api/player/profile/photo`,{
          headers:{Authorization:`Bearer ${token}`},
          cache:"no-store"
        });
        if(response.status===404) return;
        if(!response.ok) throw new Error(`Profile photo could not be loaded (HTTP ${response.status}).`);
        const blob=await response.blob();
        if(active){
          objectUrl=URL.createObjectURL(blob);
          setProfilePhotoUrl(objectUrl);
        }
      }catch(error){
        if(active) setProfilePhotoError(error instanceof Error?error.message:"Profile photo could not be loaded.");
      }
    })();
    return ()=>{
      active=false;
      if(objectUrl) URL.revokeObjectURL(objectUrl);
    };
  },[token,user?.role,photoReload]);

  function openAuth(mode:"login"|"register"="login",role:"player"|"admin"="player"){
    setAuthMode(mode);setAuthRole(role);setAuthMessage("");setVerificationUrl("");setShowPassword(false);setAuthOpen(true);
  }
  function selectAuthRole(role:"player"|"admin"){
    setAuthRole(role);setAuthMode("login");setAuthMessage("");
    if(authMode==="register") setPassword("");
    setShowPassword(false);
  }
  function togglePlayerAuthMode(){
    setAuthRole("player");setAuthMode(authMode==="register"?"login":"register");setAuthMessage("");setPassword("");setShowPassword(false);
  }
  function persistSession(accessToken:string,nextUser:User,keepSignedIn:boolean){
    try{localStorage.removeItem("tts_token");localStorage.removeItem("tts_user");localStorage.removeItem("tts_remember");}catch{}
    try{sessionStorage.removeItem("tts_token");sessionStorage.removeItem("tts_user");}catch{}
    try{
      const storage=keepSignedIn?localStorage:sessionStorage;
      storage.setItem("tts_token",accessToken);storage.setItem("tts_user",JSON.stringify(nextUser));
      if(keepSignedIn)localStorage.setItem("tts_remember","true");
    }catch{
      try{sessionStorage.setItem("tts_token",accessToken);sessionStorage.setItem("tts_user",JSON.stringify(nextUser));setRememberMe(false);}catch{}
    }
    setToken(accessToken);setUser(nextUser);
  }
  async function resendVerification(){
    setAuthBusy(true);setAuthMessage("");setVerificationUrl("");
    try{
      const response=await fetch(`${API}/api/auth/verification/resend`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:email.trim().toLowerCase()})});
      const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Could not send a verification email.");
      setAuthMessage(data.message);setVerificationUrl(data.verification_url||"");
    }catch(error){setAuthMessage(error instanceof Error?error.message:"Could not send a verification email.");}
    finally{setAuthBusy(false)}
  }
  async function savePlayerProfile(event:React.FormEvent){
    event.preventDefault();if(profileSaving)return;setProfileSaving(true);setProfileError("");
    try{
      const response=await fetch(`${API}/api/player/profile`,{method:"PATCH",headers,body:JSON.stringify({...profile,date_of_birth:profile.date_of_birth||null})});
      const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Profile could not be saved.");
      const nextUser={...user!,full_name:data.full_name};
      setUser(nextUser);
      try{for(const storage of [localStorage,sessionStorage]){const stored=storage.getItem("tts_user");if(stored)storage.setItem("tts_user",JSON.stringify(nextUser));}}catch{}
      setProfile({...profile,full_name:data.full_name});setNotice("Profile saved.");
    }catch(error){setProfileError(error instanceof Error?error.message:"Profile could not be saved.");}
    finally{setProfileSaving(false)}
  }
  async function changePlayerPassword(event:React.FormEvent){
    event.preventDefault();if(passwordSaving)return;setPasswordSaving(true);setProfileError("");
    try{
      const response=await fetch(`${API}/api/auth/password/change`,{method:"POST",headers,body:JSON.stringify(passwordDraft)});
      const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Password could not be changed.");
      const keepSignedIn=localStorage.getItem("tts_token")===token;
      persistSession(data.access_token,data.user,keepSignedIn);setPasswordDraft({current_password:"",new_password:""});setNotice(data.message);
    }catch(error){setProfileError(error instanceof Error?error.message:"Password could not be changed.");}
    finally{setPasswordSaving(false)}
  }
  async function submitAuth(e:React.FormEvent) {
    e.preventDefault();if(authBusy)return;setNotice("");setAuthMessage("");
    if(!apiConfigured){setAuthMessage("Backend URL is not configured. Set NEXT_PUBLIC_API_URL before building the production frontend.");return;}
    setAuthBusy(true);
    try{
      const normalizedEmail=email.trim().toLowerCase();
      const path=authMode==="forgot"?"password/reset/request":authRole==="admin"?"admin/login":authMode==="register"?"register":"login";
      const payload=authMode==="register"?{full_name:name.trim(),email:normalizedEmail,password,accept_terms:terms}:authMode==="forgot"?{email:normalizedEmail}:{email:normalizedEmail,password};
      const r=await fetch(`${API}/api/auth/${path}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
      const data=await r.json();
      if(!r.ok)throw new Error(typeof data.detail==="string"?data.detail:"Unable to continue.");
      if(authMode==="register"||authMode==="forgot"){
        setAuthMessage(data.message);setVerificationUrl(data.verification_url||data.reset_url||"");setAuthMode("login");setAuthRole("player");setPassword("");return;
      }
      if(data.user.role!==authRole) throw new Error("This account type is not authorized.");
      persistSession(data.access_token,data.user,authRole==="player"&&rememberMe);setAuthOpen(false);setNotice(`Welcome, ${data.user.full_name}.`);
    }catch(err:any){setAuthMessage(err instanceof Error?err.message:"Unable to continue.")}
    finally{setAuthBusy(false)}
  }
  function logout(){
    for(const storage of [localStorage,sessionStorage]){storage.removeItem("tts_token");storage.removeItem("tts_user");}localStorage.removeItem("tts_remember");
    setToken("");setUser(null);setSection("Overview");
    setAuthOpen(false);setNotice("You have signed out.");
  }
  async function post(path:string,body:object,success:string){
    if(!apiConfigured){setNotice("Backend URL is not configured for this deployment.");return false;}
    try{const r=await fetch(`${API}/api/${path}`,{method:"POST",headers,body:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Request failed");setNotice(success);await loadAll(token);return true}catch(e:any){setNotice(e.message);return false}
  }
  async function saveRule(){if(!apiConfigured){setNotice("Backend URL is not configured for this deployment.");return;}try{const r=await fetch(`${API}/api/ranking-rule`,{method:"PUT",headers,body:JSON.stringify({rule_name:"Configured demo win points",points_per_win:Number(points)})});const d=await r.json();if(!r.ok)throw new Error(d.detail);setNotice("Ranking rule saved.");loadAll(token)}catch(e:any){setNotice(e.message)}}
  async function saveSkillRatings(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();
    if(user?.role!=="admin"||!performance) return;
    if(!apiConfigured){setNotice("Backend URL is not configured for this deployment.");return;}
    const ratings={
      serve:Number(skillDraft.serve),
      forehand:Number(skillDraft.forehand),
      backhand:Number(skillDraft.backhand),
      footwork:Number(skillDraft.footwork)
    };
    if(Object.values(ratings).some(value=>!Number.isInteger(value)||value<1||value>10)){
      setNotice("Enter a whole-number skill rating from 1 to 10 for each skill.");
      return;
    }
    try{
      const response=await fetch(`${API}/api/players/${performance.player.id}/skill-ratings`,{
        method:"PUT",
        headers,
        body:JSON.stringify(ratings)
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not save player skill ratings.");
      setPerformance(current=>current?{...current,skill_ratings:data as SkillRatings}:current);
      setNotice(`Skill ratings saved for ${performance.player.full_name}.`);
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not save player skill ratings.");
    }
  }
  async function saveSelfAssessment(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();
    if(user?.role!=="player"||!apiConfigured) return;
    try{
      const response=await fetch(`${API}/api/performance/self`,{
        method:"PUT",
        headers,
        body:JSON.stringify(selfAssessmentDraft)
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not save your performance notes.");
      const assessment=typeof data.updated_at==="string"?data as PlayerSelfAssessment:null;
      setPerformance(current=>current?{...current,self_assessment:assessment}:current);
      setSelfAssessmentDraft(assessment?{
        strengths:assessment.strengths,
        improvements:assessment.improvements
      }:{strengths:"",improvements:""});
      setNotice("Your performance strengths and improvement notes were saved.");
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not save your performance notes.");
    }
  }
  async function uploadProfilePhoto(event:React.ChangeEvent<HTMLInputElement>){
    const file=event.target.files?.[0];
    event.target.value="";
    if(!file) return;
    if(!["image/jpeg","image/png","image/webp"].includes(file.type)){
      setNotice("Choose a JPEG, PNG, or WebP photo.");
      return;
    }
    if(file.size>5*1024*1024){
      setNotice("Profile photos must be 5 MB or smaller.");
      return;
    }
    if(!API||!token){setNotice("Sign in to update your profile photo.");return;}
    const formData=new FormData();
    formData.append("file",file);
    try{
      const response=await fetch(`${API}/api/player/profile/photo`,{
        method:"PUT",
        headers:{Authorization:`Bearer ${token}`},
        body:formData
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not upload your profile photo.");
      setPhotoReload(value=>value+1);
      setNotice("Profile photo updated.");
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not upload your profile photo.");
    }
  }
  async function removeProfilePhoto(){
    if(!API||!token){setNotice("Sign in to update your profile photo.");return;}
    try{
      const response=await fetch(`${API}/api/player/profile/photo`,{
        method:"DELETE",
        headers:{Authorization:`Bearer ${token}`}
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not remove your profile photo.");
      setPhotoReload(value=>value+1);
      setNotice("Profile photo removed.");
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not remove your profile photo.");
    }
  }
  async function loadTournamentFixtures(tournamentId:number){
    if(!apiConfigured) return;
    try{
      const response=await fetch(`${API}/api/tournaments/${tournamentId}/fixtures`,{cache:"no-store"});
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not load tournament fixtures.");
      setTournamentFixtures(current=>({...current,[tournamentId]:data as TournamentFixtures}));
      setOpenedFixtureTournament(tournamentId);
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not load tournament fixtures.");
    }
  }
  async function generateTournamentFixtures(tournamentId:number){
    if(!API||!token){setNotice("Sign in as an administrator to generate fixtures.");return;}
    setFixtureBusy(tournamentId);
    try{
      const response=await fetch(`${API}/api/tournaments/${tournamentId}/fixtures/generate`,{
        method:"POST",
        headers:{Authorization:`Bearer ${token}`}
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"AI fixture generation failed.");
      setTournamentFixtures(current=>({...current,[tournamentId]:data as TournamentFixtures}));
      setOpenedFixtureTournament(tournamentId);
      setNotice("AI seeding and tournament fixtures generated.");
      await loadAll(token);
    }catch(error){
      setNotice(error instanceof Error?error.message:"AI fixture generation failed.");
    }finally{
      setFixtureBusy(null);
    }
  }
  async function changeTournamentRegistration(tournament:Row){
    if(!API||!token){setNotice("Sign in as a player to register for tournaments.");return;}
    setFixtureBusy(tournament.id);
    try{
      const response=await fetch(`${API}/api/tournaments/${tournament.id}/register`,{
        method:tournament.is_registered?"DELETE":"POST",
        headers:{Authorization:`Bearer ${token}`}
      });
      const data=await response.json();
      if(!response.ok) throw new Error(data.detail||"Could not update your tournament registration.");
      setNotice(data.message||"Tournament registration updated.");
      await loadAll(token);
    }catch(error){
      setNotice(error instanceof Error?error.message:"Could not update your tournament registration.");
    }finally{
      setFixtureBusy(null);
    }
  }
  const admin=user?.role==="admin";
  const filteredPlayers=players.filter(p=>p.full_name?.toLowerCase().includes(search.toLowerCase()));
  const startMonth=new Date(month.getFullYear(),month.getMonth(),1);
  const monthEvents=events.filter(e=>{const d=new Date(e.event_date+"T00:00:00");return d.getFullYear()===month.getFullYear()&&d.getMonth()===month.getMonth()});
  const formatDate=(value:string|Date,options:Intl.DateTimeFormatOptions={year:"numeric",month:"short",day:"numeric"})=>{
    const date=value instanceof Date?value:new Date(`${value}T00:00:00`);
    return new Intl.DateTimeFormat(locale,options).format(date);
  };
  const formatNumber=(value:number)=>new Intl.NumberFormat(locale).format(value);
  const monthTitle=new Intl.DateTimeFormat(locale,{month:"long",year:"numeric"}).format(month);
  const isRegistrationOpen=(t:Row)=>t.registration_open===true;
  const primaryNav=["Overview","Players","Tournaments","Live Arena"];
  const moreNav=["Calendar","Rankings","Matches","Performance","Insights",...(user?.role==="player"?["Player Settings"]:[])];
  const navButton=(name:string)=> <button key={name} className={`nav-item ${section===name?"active":""}`} aria-current={section===name?"page":undefined} onClick={()=>{setSection(name);setMobileMenuOpen(false);if(primaryNav.includes(name))setMoreNavOpen(false);else setMoreNavOpen(true)}}><NavIcon name={name}/><span className="nav-label">{name==="Performance"?"My progress":name==="Live Arena"?"Live arena":name}</span></button>;

  const liveMatches = matches.filter(m=>m.status==="Live");
  const completedMatches = matches.filter(m=>m.status==="Completed");
  const comparisonRows = rankings.slice(0,6);
  const performanceMetrics=performance?[
    {label:"Win rate",value:performance.match_results.win_rate,max:100,display:`${formatNumber(performance.match_results.win_rate)}%`},
    {label:"Average points scored",value:performance.match_results.average_points_scored,max:99,display:formatNumber(performance.match_results.average_points_scored)},
    {label:"Average points conceded",value:performance.match_results.average_points_conceded,max:99,display:formatNumber(performance.match_results.average_points_conceded)}
  ]:[];
  const skillMetrics=performance?.skill_ratings?[
    {label:"Serve",value:performance.skill_ratings.serve},
    {label:"Forehand",value:performance.skill_ratings.forehand},
    {label:"Backhand",value:performance.skill_ratings.backhand},
    {label:"Footwork",value:performance.skill_ratings.footwork}
  ]:[];
  return (
    <main className={`app-shell ${user?.role==="admin"?"admin-theme":"player-theme"}`}>
    <aside className={`sidebar ${mobileMenuOpen?"mobile-open":""}`}>
      <div className="brand"><Image src="/logo.webp" alt="Table Tennis Station logo" width={54} height={54}/><div><b>TABLE TENNIS</b><span>STATION</span></div><button className="mobile-sidebar-close" type="button" aria-label="Close menu" onClick={()=>setMobileMenuOpen(false)}>×</button></div>
      <div className="side-label">YOUR STATION</div>
      <nav className="sidebar-nav" id="station-navigation" aria-label="Workspace navigation">
        {primaryNav.map(navButton)}
        <button className={`nav-item nav-more ${moreNavOpen?"expanded":""}`} type="button" aria-expanded={moreNavOpen} aria-controls="station-more-navigation" onClick={()=>setMoreNavOpen(open=>!open)}><NavIcon name="More"/><span className="nav-label">More</span><NavIcon name="Chevron"/></button>
        {moreNavOpen&&<div className="nav-more-items" id="station-more-navigation">{moreNav.map(navButton)}</div>}
        {admin&&<><div className="side-label admin-side-label">ADMIN TOOLS</div><button className={`nav-item ${section==="Manage"?"active":""}`} aria-current={section==="Manage"?"page":undefined} onClick={()=>{setSection("Manage");setMobileMenuOpen(false)}}><NavIcon name="Manage"/><span className="nav-label">Station settings</span></button><button className={`nav-item ${section==="Account Security"?"active":""}`} aria-current={section==="Account Security"?"page":undefined} onClick={()=>{setSection("Account Security");setMobileMenuOpen(false)}}><NavIcon name="Security"/><span className="nav-label">Account security</span></button></>}
      </nav>
      <div className="sidebar-bottom">{backendHealth?.status==="ok"&&<div className="status-dot"/>}{backendHealth?.status==="ok"?"Station API connected":apiError?"Station API unavailable":"Checking station API"}<small>{backendHealth?`${backendHealth.database.toUpperCase()} · API v${backendHealth.version}`:"Service status"}</small></div>
    </aside>
    {mobileMenuOpen&&<button className="mobile-menu-backdrop" type="button" aria-label="Close navigation menu" onClick={()=>setMobileMenuOpen(false)}/>}
    <section className="main-area">
      <header className="topbar">
        <button className="mobile-menu-toggle" type="button" aria-label="Open navigation menu" aria-expanded={mobileMenuOpen} aria-controls="station-navigation" onClick={()=>setMobileMenuOpen(true)}><span aria-hidden="true">☰</span><span>Menu</span></button>
        <div className="topbar-heading"><h1>{section}</h1></div>
        <div className="top-actions">
          <select className="outline-btn" aria-label="Regional date and number format" value={locale} onChange={e=>setLocale(e.target.value)}>
            {REGIONAL_FORMATS.map(option=><option value={option.value} key={option.value}>{option.label}</option>)}
          </select>
          {user?<><div className="user-pill"><div className="avatar">{user.full_name[0]?.toUpperCase()}</div><div><b>{user.full_name}</b><small>{user.role==="admin"?"Administrator":"Player"}</small></div></div><button className="outline-btn" onClick={logout}>Sign out</button></>:<><button className="outline-btn" onClick={()=>openAuth()}>Log in</button><button className="primary-btn" onClick={()=>openAuth("register")}>Join station</button></>}
        </div>
      </header>
      {notice&&<div className="notice" onClick={()=>setNotice("")}>{notice}<button>×</button></div>}
      {apiError&&<div className="notice" role="alert"><span>{apiError}</span><button onClick={()=>loadAll(token)}>Retry</button></div>}
      {section!=="Overview"&&FEATURE_SCENES[section]&&<div className="feature-masthead"><div className="feature-masthead-copy"><span className="kicker">{FEATURE_SCENES[section].kicker}</span><h2>{FEATURE_SCENES[section].headline}</h2><p>{FEATURE_SCENES[section].copy}</p></div><div className="feature-masthead-mark" aria-hidden="true"><NavIcon name={section}/></div></div>}
      {section==="Overview"&&<div className="content">
        <div className="hero"><div className="hero-copy"><span className="kicker">WELCOME TO THE STATION</span><h2>{user?<>Welcome back,<br/><em>{user.full_name.split(" ")[0]}.</em></>:<>Every player has<br/><em>a place to rise.</em></>}</h2><p>Your home for player profiles, tournaments, match results and the moments that move the game forward.</p><div className="hero-actions"><button className="pink-btn" onClick={()=>user?setSection(user.role==="player"?"Performance":"Manage"):openAuth("register")}>{user?(user.role==="player"?"View my progress":"Manage station"):"Create player account ↗"}</button><button className="hero-link" onClick={()=>setSection("Tournaments")}>Browse tournaments →</button></div></div><div className="hero-mark"><Image src="/logo.webp" alt="Table Tennis Station" width={250} height={250}/><span className="hero-ball" aria-hidden="true"/><div className="orbit orbit-one"/></div></div>
        <section className="feature-tiles" aria-label="Explore the station">
          <button className="feature-tile tile-players" type="button" onClick={()=>setSection("Players")} style={{backgroundImage:"linear-gradient(0deg,#080809ee 0%,#08080955 62%,#08080920 100%),url('/images/training-hanoi.webp')"}}>
            <span>COMMUNITY / 01</span><b>Meet the players</b><small>Find your people.</small><i aria-hidden="true">↗</i>
          </button>
          <button className="feature-tile tile-events" type="button" onClick={()=>setSection("Tournaments")} style={{backgroundImage:"linear-gradient(0deg,#080809ee 0%,#08080955 62%,#08080920 100%),url('/images/serve-player.webp')"}}>
            <span>COMPETE / 02</span><b>Chase the next point</b><small>Find your tournament.</small><i aria-hidden="true">↗</i>
          </button>
          <button className="feature-tile tile-matches" type="button" onClick={()=>setSection("Matches")} style={{backgroundImage:"linear-gradient(0deg,#080809ee 0%,#08080955 62%,#08080920 100%),url('/images/club-match.webp')"}}>
            <span>MATCH DAY / 03</span><b>Every score matters</b><small>Follow the results.</small><i aria-hidden="true">↗</i>
          </button>
        </section>
        <div className="stats-grid"><Stat label="Registered players" value={formatNumber(players.length)} icon="Players"/><Stat label="Tournaments" value={formatNumber(tournaments.length)} icon="Tournaments"/><Stat label="Events next 12 months" value={formatNumber(events.length)} icon="Calendar"/><Stat label="Recorded matches" value={formatNumber(matches.length)} icon="Matches"/></div>
        <button className="live-strip" type="button" onClick={()=>setSection("Live Arena")}><span className="live-pulse"></span><b>LIVE TOURNAMENT ARENA</b><span>{liveMatches.length ? `${formatNumber(liveMatches.length)} live match${liveMatches.length===1?"":"es"} right now` : "No live matches at the moment"}</span><strong>Open arena ↗</strong></button>
        <section className="international-watch" aria-labelledby="watch-heading">
          <div className="watch-copy"><span className="kicker">THE WORLD'S BIGGEST STAGE</span><h2 id="watch-heading">Feel the pace<br/><em>of the rally.</em></h2>
            <p>Catch live coverage, match highlights and replays from international table tennis.</p>
            <div className="watch-links"><a href="https://worldtabletennis.com/livevideo" target="_blank" rel="noreferrer">WTT live video ↗</a><a href="https://www.youtube.com/@WTTGlobal" target="_blank" rel="noreferrer">WTT on YouTube ↗</a></div>
            <small>Official coverage availability depends on the event and your region.</small>
          </div>
          <div className="watch-screen"><div className="watch-screen-top"><span><i/>TABLE TENNIS HIGHLIGHTS</span><div><a href="https://worldtabletennis.com/livevideo" target="_blank" rel="noreferrer">Watch live</a><a href="https://www.youtube.com/@WTTGlobal" target="_blank" rel="noreferrer">Match replays</a></div></div>
            <div className="watch-poster"><a className="watch-play" href="https://www.youtube.com/@WTTGlobal" target="_blank" rel="noreferrer" aria-label="Open World Table Tennis videos">▶</a><b>WORLD TABLE TENNIS<br/>LIVE &amp; REPLAYS</b></div>
            <div className="watch-screen-caption">Official WTT channels open in a new tab.</div>
          </div>
        </section>
        <div className="section-heading"><div><span className="kicker">AT A GLANCE</span><h2>What's happening</h2></div><button className="text-btn" onClick={()=>setSection("Calendar")}>View calendar →</button></div>
        <div className="two-grid">
          <div className="panel">
            <PanelTitle title="Upcoming tournaments" subtitle="The next competitions on the calendar"/>
            {tournaments.slice(0,4).map(t=><div className="list-row" key={t.id}><div className="date-chip">{formatDate(t.start_date,{day:"2-digit",month:"short"})}</div><div className="grow"><b>{t.name}</b><small>{t.category} · {t.venue||"Venue to be announced"}</small></div><span className="tag">{t.status}</span></div>)}
            {!tournaments.length&&<Empty text="No tournaments have been added yet."/>}
          </div>
          <div className="panel">
            <PanelTitle title="Top ranked players" subtitle="Calculated using the station points setting"/>
            {rankings.slice(0,5).map((r,i)=><div className="rank-row" key={r.player_name}><span className="rank-number">{formatNumber(i+1).padStart(2,"0")}</span><b>{r.player_name}</b><strong>{formatNumber(Number(r.points))} pts</strong></div>)}
            {!rankings.length&&<Empty text="Rankings appear after completed match results are entered."/>}
          </div>
        </div>
      </div>}
      {section==="Players"&&<div className="content"><div className="section-heading"><div><span className="kicker">THE COMMUNITY</span><h2>Player directory</h2></div><input className="search" placeholder="Search players..." value={search} onChange={e=>setSearch(e.target.value)}/></div><div className="panel table-panel"><div className="table-head"><span>PLAYER</span><span>CLUB / DISTRICT</span><span>CATEGORY</span><span>STATUS</span></div>{filteredPlayers.map(p=><div className="table-row" key={p.id}><div className="player-cell"><div className="avatar">{p.full_name?.[0]}</div><div><b>{p.full_name}</b><small>{p.email||"Player profile"}</small></div></div><span>{p.club||"—"} / {p.district||"—"}</span><span>{p.category}</span><span className="tag green">Active</span></div>)}{!filteredPlayers.length&&<Empty text="No player profiles found."/>}</div></div>}
      {section==="Tournaments"&&(
        <div className="content">
          <div className="section-heading"><div><span className="kicker">COMPETE & GROW</span><h2>Tournament centre</h2></div></div>
          {admin&&<div className="panel form-panel">
            <PanelTitle title="Create tournament" subtitle="Player registration opens when you publish an upcoming tournament. AI fixtures are currently available for singles."/>
            <form className="form-grid" onSubmit={e=>{e.preventDefault();post("tournaments",form,"Tournament created.");setForm({name:"",category:"Singles",fixture_format:"single_elimination",age_group:"Open",venue:"",start_date:"",end_date:"",status:"Upcoming",description:""})}}>
              <Field label="Tournament name"><input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></Field>
              <Field label="Format"><select value={form.category} onChange={e=>setForm({...form,category:e.target.value})}><option>Singles</option><option>Doubles</option><option>Team</option></select></Field>
              <Field label="Fixture format"><select value={form.fixture_format} onChange={e=>setForm({...form,fixture_format:e.target.value})}><option value="single_elimination">Single elimination</option><option value="round_robin">Round robin</option></select></Field>
              <Field label="Age group"><input value={form.age_group} onChange={e=>setForm({...form,age_group:e.target.value})}/></Field>
              <Field label="Venue"><input value={form.venue} onChange={e=>setForm({...form,venue:e.target.value})}/></Field>
              <Field label="Start date"><input required type="date" value={form.start_date} onChange={e=>setForm({...form,start_date:e.target.value})}/></Field>
              <Field label="End date"><input required type="date" value={form.end_date} onChange={e=>setForm({...form,end_date:e.target.value})}/></Field>
              <button className="primary-btn">Save tournament</button>
            </form>
          </div>}
          <div className="cards-grid">
            {tournaments.map(t=><div className="panel tournament-card" key={t.id}>
              <div className="card-top"><span className="tag pink">{t.category}</span><span className="tag">{t.status}</span></div>
              <h3>{t.name}</h3>
              <p>{t.description||"Competition details will be announced by the organiser."}</p>
              <div className="card-meta">◷ {formatDate(t.start_date)} — {formatDate(t.end_date)}</div>
              <div className="card-meta">⌖ {t.venue||"Venue TBA"} · {t.age_group}</div>
              <div className="card-meta">{formatNumber(Number(t.entry_count||0))} registered entrant(s) · {t.fixture_format==="round_robin"?"Round robin":"Single elimination"}</div>
              <div className="tournament-actions">
                {isRegistrationOpen(t)&&user?.role==="player"&&
                  <button className={t.is_registered?"outline-btn":"primary-btn"} disabled={fixtureBusy===t.id} onClick={()=>void changeTournamentRegistration(t)}>{fixtureBusy===t.id?"Saving…":t.is_registered?"Withdraw registration":"Register for tournament"}</button>}
                {isRegistrationOpen(t)&&!user&&<button className="primary-btn" onClick={()=>openAuth()}>Sign in to register</button>}
                {isRegistrationOpen(t)&&admin&&<span className="tag green">Open for player registration</span>}
                {user?.role==="player"&&t.is_registered&&t.fixtures_generated&&<span className="tag green">Registered · fixtures locked</span>}
                {user?.role==="player"&&t.is_registered&&!isRegistrationOpen(t)&&!t.fixtures_generated&&<span className="tag green">Registered · registration closed</span>}
                {t.fixtures_generated&&!t.is_registered&&<span className="tag">Registration closed · fixtures generated</span>}
                {!isRegistrationOpen(t)&&!t.fixtures_generated&&!(user?.role==="player"&&t.is_registered)&&<span className="tag">Registration closed</span>}
                {t.fixtures_generated&&<button className="outline-btn" onClick={()=>openedFixtureTournament===t.id?setOpenedFixtureTournament(null):void loadTournamentFixtures(t.id)}>{openedFixtureTournament===t.id?"Hide fixtures":"View fixtures"}</button>}
                {admin&&t.category==="Singles"&&Number(t.entry_count)>=2&&(!t.fixtures_generated||tournamentFixtures[t.id]?.can_regenerate)&&
                  <button className="primary-btn" disabled={fixtureBusy===t.id} onClick={()=>void generateTournamentFixtures(t.id)}>{fixtureBusy===t.id?"Generating…":t.fixtures_generated?"Regenerate AI seeds":"Generate AI fixtures"}</button>}
              </div>
              {t.category!=="Singles"&&<p className="muted">Players can register individually. Doubles/team pairing is managed by the organiser; AI fixture generation currently supports singles only.</p>}
              {t.fixtures_generated&&openedFixtureTournament===t.id&&tournamentFixtures[t.id]&&
                <div className="fixture-board">
                  <div className="fixture-seeds"><b>AI recommended seed order</b>{tournamentFixtures[t.id].seed_order.map(seed=><span key={seed.player_id}>#{seed.seed} · {seed.player_name}</span>)}</div>
                  {Array.from(new Set(tournamentFixtures[t.id].fixtures.map(fixture=>fixture.round_number))).map(round=>
                    <div className="fixture-round" key={round}>
                      <b>Round {round}</b>
                      {tournamentFixtures[t.id].fixtures.filter(fixture=>fixture.round_number===round).map(fixture=>
                        <div className="fixture-match" key={fixture.id}>
                          <span>{fixture.player_a}</span><strong>{fixture.score_a===null?"—":`${fixture.score_a} : ${fixture.score_b}`}</strong><span>{fixture.player_b}</span>
                          <small>{fixture.winner?`Winner: ${fixture.winner}`:fixture.status}</small>
                        </div>)}
                    </div>)}
                </div>}
            </div>)}
            {!tournaments.length&&<div className="panel"><Empty text="No tournaments published yet."/></div>}
          </div>
        </div>
      )}
      {section==="Live Arena"&&(
        <div className="content">
          <div className="section-heading">
            <div>
              <span className="kicker">COURT-SIDE, AS IT HAPPENS</span>
              <h2>Live tournament arena</h2>
              <p className="muted" role="status" aria-live="polite">{liveError?`${liveError} Retrying automatically.`:liveUpdatedAt?`Public scores update every 3 seconds. Last update ${new Date(liveUpdatedAt).toLocaleTimeString()}.`:"Connecting to public live scores..."}</p>
            </div>
            <div className="live-actions">
              <span className="live-badge"><i/> {liveError?"RECONNECTING":liveUpdatedAt?"LIVE UPDATES":"CONNECTING"}</span>
              <button className="outline-btn" onClick={()=>setLiveRefreshRequest(value=>value+1)}>Refresh scores</button>
            </div>
          </div>
          <div className="live-grid">
            {liveMatches.map(m=>(
              <div className="live-card" key={m.id}>
                <div className="live-card-top"><span className="live-badge"><i/> LIVE NOW</span><span className="tag">{m.category}</span></div>
                <div className="court-label">COURT MATCH · #{m.id}</div>
                <div className="live-contest"><div><b>{m.player_a}</b><small>Side A</small></div><strong>{formatNumber(Number(m.score_a))}</strong></div>
                <div className="live-contest"><div><b>{m.player_b}</b><small>Side B</small></div><strong>{formatNumber(Number(m.score_b))}</strong></div>
                <div className="live-foot">Tournament #{formatNumber(Number(m.tournament_id))} · {m.match_date?formatDate(m.match_date):"Date TBA"}</div>
              </div>
            ))}
            {!liveMatches.length&&<div className="panel"><Empty text="No matches are live right now. An administrator can mark a scheduled match as Live from the Matches section."/></div>}
          </div>
          <div className="panel">
            <PanelTitle title="Recent completed matches" subtitle="Latest verified results recorded in the station database"/>
            {completedMatches.slice(0,8).map(m=>(
              <div className="match-row" key={m.id}>
                <div><b>{m.player_a}</b><small>{m.category} · Completed</small></div>
                <strong>{formatNumber(Number(m.score_a))} : {formatNumber(Number(m.score_b))}</strong>
                <div><b>{m.player_b}</b><small>{m.winner ? `Winner: ${m.winner}` : "Result recorded"}</small></div>
              </div>
            ))}
            {!completedMatches.length&&<Empty text="Completed match results will appear here."/>}
          </div>
        </div>
      )}
      {section==="Performance"&&(
        <div className="content">
          <div className="section-heading">
            <div>
              <span className="kicker">PLAYER DEVELOPMENT</span>
              <h2>Strength & weakness</h2>
              <p className="muted">Review recorded singles results, administrator-assessed skills, and player-entered development notes.</p>
            </div>
            {performance&&<span className="tag pink">{performance.player.full_name} · {performance.player.category}</span>}
          </div>
          {admin&&<div className="panel form-panel">
            <PanelTitle title="Select player and assess skills" subtitle="Rate each skill from 1 (needs development) to 10 (strong). Only administrators can save ratings."/>
            <Field label="Player">
              <select value={selectedPerformancePlayer} onChange={e=>setSelectedPerformancePlayer(e.target.value)}>
                <option value="">Select a player</option>
                {players.map(p=><option value={p.id} key={p.id}>{p.full_name}</option>)}
              </select>
            </Field>
            {performance&&<form className="form-grid" onSubmit={saveSkillRatings}>
              <Field label="Serve (1–10)"><input required type="number" min="1" max="10" step="1" value={skillDraft.serve} onChange={e=>setSkillDraft({...skillDraft,serve:e.target.value})}/></Field>
              <Field label="Forehand (1–10)"><input required type="number" min="1" max="10" step="1" value={skillDraft.forehand} onChange={e=>setSkillDraft({...skillDraft,forehand:e.target.value})}/></Field>
              <Field label="Backhand (1–10)"><input required type="number" min="1" max="10" step="1" value={skillDraft.backhand} onChange={e=>setSkillDraft({...skillDraft,backhand:e.target.value})}/></Field>
              <Field label="Footwork (1–10)"><input required type="number" min="1" max="10" step="1" value={skillDraft.footwork} onChange={e=>setSkillDraft({...skillDraft,footwork:e.target.value})}/></Field>
              <button className="primary-btn">Save skill ratings</button>
            </form>}
          </div>}
          {performanceError&&<p className="warning-note" role="alert">{performanceError}</p>}
          {performance&&<>
            <div className="stats-grid">
              <Stat label="Completed singles" value={formatNumber(performance.match_results.matches_played)} icon="Matches"/>
              <Stat label="Wins" value={formatNumber(performance.match_results.wins)} icon="Rankings"/>
              <Stat label="Losses" value={formatNumber(performance.match_results.losses)} icon="Rankings"/>
              <Stat label="Win rate (%)" value={`${formatNumber(performance.match_results.win_rate)}%`} icon="Performance"/>
            </div>
            <div className="two-grid">
              <div className="panel chart-panel">
                <PanelTitle title="Match performance" subtitle="Calculated from completed singles matches recorded under this player's exact name."/>
                {performance.match_results.matches_played?
                  <div className="bar-chart">{performanceMetrics.map((metric,i)=><div className="bar-row" key={metric.label}><span>{metric.label}</span><div className="bar-track"><div className="bar-fill" style={{width:`${Math.max(0,Math.min(100,metric.value/metric.max*100))}%`,animationDelay:`${i*90}ms`}}/></div><b>{metric.display}</b></div>)}</div>
                  :<Empty text="No completed singles results are recorded for this player yet."/>}
              </div>
              <div className="panel chart-panel">
                <PanelTitle title="Skill strengths & development areas" subtitle="Administrator-assessed ratings. Higher values indicate stronger assessed skills."/>
                {skillMetrics.length?
                  <div className="bar-chart">{skillMetrics.map((metric,i)=><div className="bar-row" key={metric.label}><span>{metric.label}</span><div className="bar-track"><div className="bar-fill" style={{width:`${metric.value*10}%`,animationDelay:`${i*90}ms`}}/></div><b>{metric.value}/10</b></div>)}</div>
                  :<Empty text="No skill ratings yet. An administrator can assess the player using the form above."/>}
              </div>
            </div>
            <div className="panel form-panel">
              <PanelTitle title="Player-reported strengths & improvement plan" subtitle="Private to this player and station administrators. These notes are not used in AI fixture requests."/>
              {user?.role==="player"?<form className="form-grid" onSubmit={saveSelfAssessment}>
                <Field label="My strengths"><textarea maxLength={2000} rows={5} value={selfAssessmentDraft.strengths} onChange={e=>setSelfAssessmentDraft({...selfAssessmentDraft,strengths:e.target.value})} placeholder="What parts of your game feel strong?"/></Field>
                <Field label="Areas I want to improve"><textarea maxLength={2000} rows={5} value={selfAssessmentDraft.improvements} onChange={e=>setSelfAssessmentDraft({...selfAssessmentDraft,improvements:e.target.value})} placeholder="What would you like to work on next?"/></Field>
                <button className="primary-btn">Save my notes</button>
              </form>:<div className="assessment-readonly">
                <div><b>Reported strengths</b><p>{performance.self_assessment?.strengths||"No player-reported strengths yet."}</p></div>
                <div><b>Improvement goals</b><p>{performance.self_assessment?.improvements||"No player-reported improvement goals yet."}</p></div>
              </div>}
            </div>
            <p className="warning-note">Match statistics use completed singles records only and are not an official ranking or coaching diagnosis. Doubles results and names that differ from the registered player name are not attributed.</p>
          </>}
        </div>
      )}
      {section==="Player Settings"&&user?.role==="player"&&<div className="content">
        <div className="section-heading"><div><h2>My profile</h2><p className="muted">Update your details, photo, and password.</p></div></div>
        {profileError&&<p className="warning-note" role="alert">{profileError}</p>}
        <div className="panel profile-settings">
          <div className="profile-photo-preview">
            {profilePhotoUrl?<Image src={profilePhotoUrl} alt="Your profile photo" width={144} height={144} unoptimized/>:<div className="avatar">{user.full_name[0]?.toUpperCase()}</div>}
          </div>
          <div className="profile-photo-controls">
            <h3>Profile photo</h3><p className="muted">JPEG, PNG, or WebP image, up to 5 MB.</p>
            <input ref={profilePhotoInput} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={event=>void uploadProfilePhoto(event)}/>
            <div className="tournament-actions"><button className="primary-btn" type="button" onClick={()=>profilePhotoInput.current?.click()}>Choose photo</button><button className="outline-btn" type="button" disabled={!profilePhotoUrl} onClick={()=>void removeProfilePhoto()}>Remove photo</button></div>
            {profilePhotoError&&<p className="warning-note" role="alert">{profilePhotoError}</p>}
          </div>
        </div>
        <div className="panel form-panel profile-form-panel">
          <PanelTitle title="Player details" subtitle="Your verified email is your sign-in address."/>
          <p className="verified-email"><NavIcon name="Security"/> {user.email} <span>Verified</span></p>
          <form className="form-grid" onSubmit={savePlayerProfile}>
            <Field label="Full name"><input required minLength={2} maxLength={120} autoComplete="name" value={profile.full_name} onChange={e=>setProfile({...profile,full_name:e.target.value})}/></Field>
            <Field label="Phone number"><input type="tel" autoComplete="tel" value={profile.phone} onChange={e=>setProfile({...profile,phone:e.target.value})}/></Field>
            <Field label="Date of birth"><input type="date" value={profile.date_of_birth} onChange={e=>setProfile({...profile,date_of_birth:e.target.value})}/></Field>
            <Field label="Gender"><select value={profile.gender} onChange={e=>setProfile({...profile,gender:e.target.value})}><option value="">Prefer not to say</option><option>Male</option><option>Female</option><option>Other</option></select></Field>
            <Field label="Playing hand"><select value={profile.playing_hand} onChange={e=>setProfile({...profile,playing_hand:e.target.value})}><option value="">Select playing hand</option><option>Right</option><option>Left</option></select></Field>
            <Field label="Category"><select value={profile.category} onChange={e=>setProfile({...profile,category:e.target.value})}><option>Open</option><option>Junior</option><option>Senior</option><option>Veteran</option></select></Field>
            <Field label="Club"><input maxLength={120} value={profile.club} onChange={e=>setProfile({...profile,club:e.target.value})}/></Field>
            <Field label="District"><input maxLength={100} value={profile.district} onChange={e=>setProfile({...profile,district:e.target.value})}/></Field>
            <button className="primary-btn" disabled={profileSaving}>{profileSaving?"Saving…":"Save profile"}</button>
          </form>
        </div>
        <div className="panel form-panel"><PanelTitle title="Change password" subtitle="Use at least 12 characters. Other signed-in sessions will end."/>
          <form className="form-grid" onSubmit={changePlayerPassword}>
            <Field label="Current password"><input required type="password" autoComplete="current-password" value={passwordDraft.current_password} onChange={e=>setPasswordDraft({...passwordDraft,current_password:e.target.value})}/></Field>
            <Field label="New password"><input required type="password" minLength={12} maxLength={128} autoComplete="new-password" value={passwordDraft.new_password} onChange={e=>setPasswordDraft({...passwordDraft,new_password:e.target.value})}/></Field>
            <button className="primary-btn" disabled={passwordSaving}>{passwordSaving?"Updating…":"Update password"}</button>
          </form>
        </div>
      </div>}
      {section==="Account Security"&&admin&&<div className="content">
        <div className="section-heading"><div><span className="kicker">ADMINISTRATOR ACCOUNT</span><h2>Account security</h2><p className="muted">Your admin identity is managed separately from station and player data.</p></div></div>
        <div className="panel form-panel">
          <PanelTitle title="Manage administrator account" subtitle="Update the admin login credentials in your API hosting environment."/>
          <p className="muted">Set ADMIN_EMAIL and ADMIN_PASSWORD in Render's environment settings (or backend/.env locally), then restart or redeploy the API. Never commit the password to source control.</p>
        </div>
      </div>}
      {section==="Calendar"&&(
        <div className="content">
          <div className="section-heading">
            <div><span className="kicker">PLAN YOUR SEASON</span><h2>12-month event calendar</h2><p className="muted">Events are shown for the coming 365 days.</p></div>
            <div className="month-controls">
              <button className="outline-btn" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()-1,1))}>←</button>
              <b>{monthTitle}</b>
              <button className="outline-btn" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()+1,1))}>→</button>
            </div>
          </div>
          {admin&&<div className="panel form-panel">
            <PanelTitle title="Add calendar event" subtitle="Publish training, trials, tournaments and federation dates"/>
            <form className="form-grid" onSubmit={e=>{e.preventDefault();post("events",eventForm,"Calendar event added.");setEventForm({title:"",event_type:"Tournament",event_date:"",venue:"",description:""})}}>
              <Field label="Event title"><input required value={eventForm.title} onChange={e=>setEventForm({...eventForm,title:e.target.value})}/></Field>
              <Field label="Type"><select value={eventForm.event_type} onChange={e=>setEventForm({...eventForm,event_type:e.target.value})}><option>Tournament</option><option>Training</option><option>Selection trial</option><option>Meeting</option><option>General</option></select></Field>
              <Field label="Date"><input required type="date" value={eventForm.event_date} onChange={e=>setEventForm({...eventForm,event_date:e.target.value})}/></Field>
              <Field label="Venue"><input value={eventForm.venue} onChange={e=>setEventForm({...eventForm,venue:e.target.value})}/></Field>
              <button className="primary-btn">Add event</button>
            </form>
          </div>}
          <div className="panel calendar-panel">
            <div className="calendar-title"><b>{monthTitle}</b><span>{formatNumber(monthEvents.length)} event(s)</span></div>
            <div className="calendar-list">
              {monthEvents.map(ev=><div className="calendar-event" key={ev.id}>
                <div className="event-date"><b>{formatDate(ev.event_date,{day:"numeric"})}</b><small>{formatDate(ev.event_date,{month:"short"})}</small></div>
                <div className="grow"><b>{ev.title}</b><small>{ev.event_type} · {ev.venue||"Venue to be announced"}</small></div>
              </div>)}
              {!monthEvents.length&&<Empty text="No events in this month yet. Administrators can add confirmed events."/>}
            </div>
          </div>
        </div>
      )}
      {section==="Rankings"&&(
        <div className="content">
          <div className="section-heading"><div><span className="kicker">EARN YOUR PLACE</span><h2>Player rankings</h2><p className="muted">Calculated from recorded completed matches using the current configurable points rule.</p></div></div>
          <div className="panel table-panel">
            <div className="table-head ranking-head"><span>RANK</span><span>PLAYER</span><span>POINTS</span></div>
            {rankings.map(r=><div className="table-row ranking-head" key={r.player_name}><b className="rank-number">#{formatNumber(Number(r.rank))}</b><b>{r.player_name}</b><strong>{formatNumber(Number(r.points))} pts</strong></div>)}
            {!rankings.length&&<Empty text="No ranking points yet. Complete a match to begin the demo ranking table."/>}
          </div>
          <p className="warning-note">Demo calculation only — an authorized ranking officer must approve the official points policy before real rankings are published.</p>
        </div>
      )}
      {section==="Matches"&&<div className="content"><div className="section-heading"><div><span className="kicker">THE GAME, RECORDED</span><h2>Match results</h2></div></div>{admin&&<div className="panel form-panel"><PanelTitle title="Record match result" subtitle="Select the event format and enter the final score"/><form className="form-grid" onSubmit={e=>{e.preventDefault();post("matches",{...matchForm,tournament_id:Number(matchForm.tournament_id),score_a:Number(matchForm.score_a),score_b:Number(matchForm.score_b)},"Match saved.");setMatchForm({tournament_id:"",category:"Singles",player_a:"",player_b:"",score_a:"0",score_b:"0",match_date:"",status:"Scheduled"})}}><Field label="Tournament"><select required value={matchForm.tournament_id} onChange={e=>setMatchForm({...matchForm,tournament_id:e.target.value})}><option value="">Select tournament</option>{tournaments.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></Field><Field label="Format"><select value={matchForm.category} onChange={e=>setMatchForm({...matchForm,category:e.target.value})}><option>Singles</option><option>Doubles</option></select></Field><Field label="Side A (player / pair)"><input required value={matchForm.player_a} onChange={e=>setMatchForm({...matchForm,player_a:e.target.value})}/></Field><Field label="Side B (player / pair)"><input required value={matchForm.player_b} onChange={e=>setMatchForm({...matchForm,player_b:e.target.value})}/></Field><Field label="Score A"><input type="number" min="0" value={matchForm.score_a} onChange={e=>setMatchForm({...matchForm,score_a:e.target.value})}/></Field><Field label="Score B"><input type="number" min="0" value={matchForm.score_b} onChange={e=>setMatchForm({...matchForm,score_b:e.target.value})}/></Field><Field label="Match date"><input type="date" value={matchForm.match_date} onChange={e=>setMatchForm({...matchForm,match_date:e.target.value})}/></Field><Field label="Match status"><select value={(matchForm as any).status||"Scheduled"} onChange={e=>setMatchForm({...matchForm,...({status:e.target.value} as any)})}><option>Scheduled</option><option>Live</option><option>Completed</option></select></Field><button className="primary-btn">Save match</button></form></div>}<div className="panel table-panel">{matches.map(m=><div className="match-row" key={m.id}><div><b>{m.player_a}</b><small>{m.category} · {m.status}</small></div>      <strong>{formatNumber(Number(m.score_a))} : {formatNumber(Number(m.score_b))}</strong><div><b>{m.player_b}</b><small>{m.winner?`Winner: ${m.winner}`:"Awaiting result"}</small></div></div>)}{!matches.length&&<Empty text="No match records yet."/>}</div></div>}
      {section==="Insights"&&<div className="content"><div className="section-heading"><div><span className="kicker">PERFORMANCE, MADE CLEAR</span><h2>Player insights & comparison</h2><p className="muted">A simple comparison of recorded demo ranking points. Official federation ranking methodology must be approved separately.</p></div></div>
        <div className="insight-grid"><div className="panel chart-panel"><PanelTitle title="Ranking points comparison" subtitle="Top six players by current recorded points"/>{comparisonRows.length ? <div className="bar-chart">{comparisonRows.map((r,i)=><div className="bar-row" key={r.player_name}><span>{r.player_name}</span><div className="bar-track"><div className="bar-fill" style={{width:`${Math.max(4, Math.min(100, (Number(r.points)/(Number(comparisonRows[0]?.points)||1))*100))}%`,animationDelay:`${i*90}ms`}}/></div><b>{formatNumber(Number(r.points))}</b></div>)}</div> : <Empty text="Player comparisons will appear after verified match results generate ranking points."/>}</div>
        <div className="panel"><PanelTitle title="Station performance" subtitle="Current database activity"/><div className="metric-list"><div><span>Registered players</span><b>{formatNumber(players.length)}</b></div><div><span>Completed matches</span><b>{formatNumber(completedMatches.length)}</b></div><div><span>Live matches</span><b>{formatNumber(liveMatches.length)}</b></div><div><span>Published tournaments</span><b>{formatNumber(tournaments.length)}</b></div></div><p className="muted">Comparisons are based only on data currently stored in this local database. No player statistics are invented.</p></div></div>
      </div>}
      {section==="Manage"&&admin&&<div className="content"><div className="section-heading"><div><span className="kicker">STATION CONTROL</span><h2>Administrator workspace</h2></div></div><div className="panel form-panel"><PanelTitle title="Ranking policy settings" subtitle="Set demo points per match win. This is not an official federation formula."/><div className="form-grid"><Field label="Points per win"><input type="number" min="0" max="1000" value={points} onChange={e=>setPoints(e.target.value)}/></Field><button className="primary-btn" onClick={saveRule}>Save ranking rule</button></div></div><div className="panel"><PanelTitle title="Administrator permissions" subtitle="The API checks the separately configured admin email and password."/><p className="muted">Player self-registration never grants administrator privileges. Keep the Render environment password private.</p></div></div>}

      <footer className="footer"><span>© {new Intl.NumberFormat(locale,{useGrouping:false}).format(new Date().getFullYear())} Table Tennis Station</span><div><a href="/terms">Terms & Conditions</a><a href="/privacy">Privacy Policy</a><a href="/image-credits">Image credits</a></div></footer>
    </section>
    {authOpen&&<div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setAuthOpen(false)}}>
      <div className="auth-modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button className="close" type="button" aria-label="Close sign in" onClick={()=>setAuthOpen(false)}>×</button>
        <div className="modal-brand"><div className="auth-logo-stage"><Image src="/logo.webp" alt="Table Tennis Station" width={88} height={88}/></div></div>
        <h2 id="auth-title">{authMode==="register"?"Create player account":authMode==="forgot"?"Reset password":authRole==="admin"?"Admin sign in":"Player sign in"}</h2>
        {authMode!=="forgot"&&<div className="auth-role-switch" aria-label="Choose account type">
          <button type="button" className={authRole==="player"?"selected":""} aria-pressed={authRole==="player"} onClick={()=>selectAuthRole("player")}>Player</button>
          <button type="button" className={authRole==="admin"?"selected":""} aria-pressed={authRole==="admin"} onClick={()=>selectAuthRole("admin")}>Admin</button>
        </div>}
        <form onSubmit={submitAuth} onInvalidCapture={event=>{
          event.preventDefault();
          setAuthMessage(authRole==="admin"?"Enter your administrator email and password.":authMode==="register"?"Enter your name, email, and a password of at least 12 characters.":authMode==="forgot"?"Enter the email address for your player account.":"Enter a valid email and password.");
        }} className="auth-form">
          {authMessage&&<p className="auth-message" role="status">{authMessage}</p>}
          {verificationUrl&&<a className="dev-account-link" href={verificationUrl}>{verificationUrl.includes("reset-password#")?"Open password reset link":"Open email verification link"}</a>}
          {authRole==="player"&&authMode==="login"&&authMessage.toLowerCase().includes("verify your email")&&<button type="button" className="text-btn" disabled={authBusy} onClick={()=>void resendVerification()}>Resend verification email</button>}
          {authMode==="register"&&<Field label="Full name"><input required minLength={2} autoComplete="name" placeholder="Full name" value={name} onChange={e=>setName(e.target.value)}/></Field>}
          <Field label="Email"><input required type="email" autoComplete={authMode==="register"?"email":"username"} autoCapitalize="none" autoCorrect="off" spellCheck={false} inputMode="email" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)}/></Field>
          {authMode!=="forgot"&&<Field label={authMode==="register"?"Password (12 characters minimum)":authRole==="admin"?"Admin password":"Password"}>
            <div className="password-field">
              <input required type={showPassword?"text":"password"} minLength={authMode==="register"?12:authRole==="admin"?12:1} maxLength={128} autoComplete={authMode==="register"?"new-password":"current-password"} autoCapitalize="none" autoCorrect="off" spellCheck={false} placeholder="Password" value={password} onChange={e=>setPassword(e.target.value)}/>
              <button className="toggle-password" type="button" aria-label={showPassword?"Hide password":"Show password"} onClick={()=>setShowPassword(!showPassword)}><span aria-hidden="true">{showPassword?"Hide":"Show"}</span></button>
            </div>
          </Field>}
          {authMode==="login"&&<div className="auth-login-options">
            {authRole==="player"&&<label className="remember-me"><input type="checkbox" checked={rememberMe} onChange={e=>setRememberMe(e.target.checked)}/><span>Keep me signed in</span></label>}
            {authRole==="player"&&<button type="button" className="forgot-password" onClick={()=>{setAuthMode("forgot");setAuthMessage("");setVerificationUrl("");setPassword("")}}>Forgot password?</button>}
          </div>}
          {authMode==="register"&&<label className="terms-check"><input type="checkbox" checked={terms} onChange={e=>setTerms(e.target.checked)}/><span>I agree to the <a href="/terms" target="_blank">Terms &amp; Conditions</a> and <a href="/privacy" target="_blank">Privacy Policy</a>.</span></label>}
          <button className="pink-btn full" disabled={authBusy||(authMode==="register"&&!terms)}>{authBusy?(authMode==="forgot"?"Sending link...":"Please wait..."):authMode==="register"?"Create account":authMode==="forgot"?"Send reset link":authRole==="admin"?"Admin sign in":"Sign in"}</button>
        </form>
        {authRole==="player"&&<div className="switch-auth">{authMode==="forgot"?<button type="button" onClick={()=>{setAuthMode("login");setAuthMessage("")}}>Back to sign in</button>:<><span>{authMode==="register"?"Already have an account?":"New to the station?"}</span><button type="button" onClick={togglePlayerAuthMode}>{authMode==="register"?"Sign in":"Create account"}</button></>}</div>}
      </div>
    </div>}
    </main>
  );
}


function Stat({label,value,icon}:{label:string;value:string|number;icon:string}){return <div className="stat-card"><NavIcon name={icon}/><div><strong>{value}</strong><small>{label}</small></div></div>}
function NavIcon({name}:{name:string}){
  const paths:Record<string,string>={
    Overview:"M3 10.8 12 3l9 7.8V21h-6v-6H9v6H3z",
    Players:"M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2m7-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8m7-7.5a4 4 0 0 1 0 7.75M17 15h1a4 4 0 0 1 4 4v2",
    Tournaments:"M8 21h8m-4-4v4M7 4h10v4a5 5 0 0 1-10 0zm0 2H4v2a4 4 0 0 0 4 4m9-6h3v2a4 4 0 0 1-4 4",
    "Live Arena":"M12 21s-8-4.4-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6.6-8 11-8 11Z",
    Calendar:"M4 5h16v16H4zM8 3v4m8-4v4M4 10h16",
    Rankings:"m4 16 5-5 4 3 7-8m-6 0h6v6",
    Matches:"M12 3v18m9-9H3m2.6-6.4 12.8 12.8m0-12.8L5.6 18.4M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z",
    Performance:"M4 19V5m0 14h17M8 15l4-4 3 2 5-6",
    Insights:"M12 3a7 7 0 0 0-4 12.75V19h8v-3.25A7 7 0 0 0 12 3Zm-3 19h6m-5-7h4",
    "Player Settings":"M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm0-12v2m0 13v2m8.5-8.5h-2m-13 0h-2m14.5-6-1.4 1.4M5.4 18.6 4 20m16 0-1.4-1.4M5.4 5.4 4 4",
    More:"M5 12h.01M12 12h.01M19 12h.01",
    Chevron:"m9 18 6-6-6-6",
    Manage:"M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Zm0-5v2m0 14v2m9-9h-2M5 12H3m15.4-6.4L17 7m-10 10-1.4 1.4m12.8 0L17 17M7 7 5.6 5.6",
    Security:"M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Zm-3-11 2 2 4-4"
  };
  return <svg className={`nav-icon nav-icon-${name.toLowerCase().replace(/\s+/g,"-")}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]||paths.Overview}/></svg>;
}
function PanelTitle({title,subtitle}:{title:string;subtitle:string}){return <div className="panel-title"><div><h3>{title}</h3><p>{subtitle}</p></div></div>}
function Empty({text}:{text:string}){return <div className="empty">{text}</div>}
function Field({label,children}:{label:string;children:React.ReactNode}){return <label className="field"><span>{label}</span>{children}</label>}
