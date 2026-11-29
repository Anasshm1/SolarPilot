# SolarPilot: Project Summary

**One sentence:** SolarPilot helps Tunisian solar installers turn a photo of an electricity bill into a professional price offer in minutes, using AI.

## The problem

Solar panels are growing fast in Tunisia: more than 150,000 homes already have them, and installations grew over 60% in 2025. But installer companies still do everything by hand. They read the STEG bill, do the maths in Excel, write the offer, and prepare the PROSOL/ANME paperwork. This is slow and error-prone, and while they're slow, customers go to a competitor.

## Who it's for

Small and medium solar installer companies in Tunisia. They pay for the app; the household doesn't.

## What our app does

1. The company takes a photo of the customer's electricity bill.
2. The app reads the bill using AI.
3. It works out how many panels the customer needs.
4. It shows how much money the customer will save and how long until the panels pay for themselves.
5. It makes a clean price offer (PDF) that the company sends to the customer.
6. It tracks each customer, from the first offer to the finished installation.

## AI features

- **Bill reader:** reads consumption and tariff from a photo of the STEG bill.
- **Roof checker:** finds obstacles on the roof (water tanks, satellite dishes, shade) from photos and estimates the usable space.
- **Usage guessing:** estimates the customer's electricity use for every month of the year from just one bill.
- **Darija assistant:** answers customer questions in darija or French using the offer and the PROSOL/STEG rules. The installer checks the answer before sending.
- **Paperwork checker:** checks that the ANME file is complete and readable before it's sent.

## Why installers would pay

- Faster offers mean more signed customers. One extra customer a month pays for the app many times over.
- Fewer mistakes and fewer rejected files.
- Less time answering the same questions again and again.

## Why it fits Tunisia

It understands STEG bills, Tunisian electricity prices, the PROSOL programs and the ANME process, and it speaks darija. Foreign tools don't do any of this.

## Business model

Monthly subscription per installer company. The price will be tested in interviews.

## Competition

Mostly Excel and paper. Foreign tools like OpenSolar or PVsyst aren't adapted to Tunisian bills, prices and paperwork.

## School project

ENISo IA2 microproject, an improved combination of projects 19 (SolarROI), 04 (DevisExpress) and 03 (EnergyWatch). It's 100% software, built with Python, Streamlit, SQLite, a vision LLM and RAG.
