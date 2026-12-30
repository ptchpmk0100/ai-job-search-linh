% Intro Options
\ProvidesClass{motivation}[2026/10/30 Motivational letter class]
\NeedsTeXFormat{LaTeX2e}
\LoadClass{article}

% Package Imports
\usepackage[hmargin=2.3cm, vmargin=2.3cm]{geometry}
\usepackage[hidelinks]{hyperref}
\usepackage[usenames,dvipsnames]{xcolor}
\usepackage{titlesec}
\usepackage[absolute]{textpos}
\usepackage{fontspec,xltxtra,xunicode}
\usepackage{eso-pic}
\usepackage{tikz}

% Color definitions (match cover.cls, plus the banner colour)
\definecolor{date}{HTML}{666666}
\definecolor{primary}{HTML}{2b2b2b}
\definecolor{headings}{HTML}{6A6A6A}
\definecolor{subheadings}{HTML}{333333}
\definecolor{banner}{HTML}{2C3E50}

% Set main fonts - shared OpenFonts folder lives in ../cover_letters/, so
% this class only compiles correctly from inside motivational_letters/
\setmainfont[Color=primary, Path = ../cover_letters/OpenFonts/fonts/lato/,BoldItalicFont=Lato-RegIta,BoldFont=Lato-Reg,ItalicFont=Lato-LigIta]{Lato-Lig}
\setsansfont[Scale=MatchLowercase,Mapping=tex-text, Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-ExtraLight}

\setlength{\TPHorizModule}{1mm}
\setlength{\TPVertModule}{1mm}

% Banner height: a fixed-height colour block drawn in the page-background
% layer (eso-pic), so it never shifts with content length. The body must
% leave room for it with \bannerspace below.
\newlength{\bannerheight}
\setlength{\bannerheight}{3.6cm}

% Banner command: full name, then the role title exactly as the posting
% words it. Reproduces the layout of the reference image (name + title in a
% solid colour block) without reusing its artwork.
\newcommand{\motivationbanner}[2]{%
  \AddToShipoutPictureBG*{%
    \begin{tikzpicture}[remember picture, overlay]
      \fill[banner] (current page.north west) rectangle
        ([yshift=-\bannerheight]current page.north east);
      \node[anchor=north west, text=white, align=left,
            text width=0.82\paperwidth, inner sep=0pt]
        at ([xshift=2.3cm,yshift=-1.25cm]current page.north west)
        {\fontspec[Path = ../cover_letters/OpenFonts/fonts/lato/]{Lato-Bla}\fontsize{26pt}{30pt}\selectfont #1};
      \node[anchor=north west, text=white, align=left,
            text width=0.82\paperwidth, inner sep=0pt]
        at ([xshift=2.3cm,yshift=-2.35cm]current page.north west)
        {\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{13pt}{17pt}\selectfont #2};
    \end{tikzpicture}%
  }%
}

% Vertical space the body must reserve so it starts below the banner. The
% page's own top margin (vmargin=2.3cm) already accounts for part of
% \bannerheight, so this only needs the remainder plus a small breathing
% gap (3.6cm banner - 2.3cm margin + 0.3cm gap = 1.6cm).
\newcommand{\bannerspace}{\vspace*{1.6cm}}

% Date command (reused from cover.cls)
\newcommand{\currentdate}[1]{\raggedleft\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont {#1 \\} \normalfont}

% Recipient block: company name, then an optional line for a named contact
% and/or a postcode or city - only lines the posting actually stated.
\newcommand{\companyname}[1]{\raggedright\fontspec[Path = ../cover_letters/OpenFonts/fonts/lato/]{Lato-Bol}\fontsize{12pt}{14pt}\selectfont {#1 \\} \normalfont}

\newcommand{\companyaddress}[1]{\raggedright\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont {#1 \\}\mbox{}\\ \normalfont}

% Letter content command
\newcommand{\lettercontent}[1]{\raggedright\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont {#1 \\}\mbox{}\\ \normalfont}

\newcommand{\closing}[1]{\raggedright\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont {#1 \\}\mbox{}\\\mbox{}\\ \normalfont}

\newcommand{\signature}[1]{\raggedright\fontspec[Path = ../cover_letters/OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont {#1 \\} \normalfont}
