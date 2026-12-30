# Literature

## Status legend

- **verified**: the PM/agent read the cited parts of the source (UC-002, 27 Nov 2026).
- **verified (metadata)**: authors, title, venue, year, pages and DOI checked against the
  publisher, Crossref or OpenAlex; the body was not read (paywalled). Cite such a source
  only for what is stated next to it, e.g. "as attributed by X".
- **to-verify**: do not cite until checked.

## References

| Key | Reference | Use | Status |
|---|---|---|---|
| pincay2021 | Pincay, J., Portmann, E., Terán, L. (2021). Mining Linguistic Summaries in Traffic. IJCCI 2021, Vol. 1: FCTA, SciTePress, 169–176. DOI 10.5220/0010650100003063 (CC BY-NC-ND 4.0) | baseline method; validity Eq. (2) p. 170; restrictions left out, "did not add value" (§3.2, p. 172); β = 0.6 and quantifier curves (Fig. 2) p. 172; **subsets mined separately**: single highways, example A12, and Bern by dayparts, "almost the same for each daypart" (§4.2, p. 173); **survey of 20 people** (§4.4, pp. 174–175): 95 % without experience in traffic data analysis, about 63 % helped by the summaries on the incident map, 90 % found them useful for the criticality map, about 60 % found them rather basic and wanted more detail; future work = finer granularity, quality measures, regions (§5, p. 175) | verified (full text, incl. Fig. 2; re-read completely 30 Dec 2026) |
| pincay2022 | Pincay Nieves, J. (2022). Fuzzifying Geospatial Traffic Data to Convey Information. In *Smart Urban Logistics: Improving Delivery Services by Computational Intelligence*, Fuzzy Management Methods, Springer, 59–87. DOI 10.1007/978-3-031-16704-1_4 | related work: validity-only linguistic summaries of Swiss highway incidents and Bern traffic criticality (β = 0.6, §4.2.3.2, pp. 77–78; no restriction R for the incident data, p. 78); summaries of single highways and dayparts mined separately, with no comparison to the network-wide ones beyond noting that the daypart summaries were "almost the same" (pp. 80–81); 20-person survey: summaries helpful but not detailed enough (§4.2.6, pp. 83–84); no coverage, quality measure or regional validity (see below) | verified (full text of ch. 4, PDF supplied to the PM, 4 Dec 2026; issue #53) |
| pincay2026 | Pincay, J., Mancera, J., Walther, J., Terán, L. (2026). From Structured Data to Semantic Insight: A Hybrid Machine Learning Framework for Swiss Traffic Safety Analysis. ICEDEG 2026, 419–425. DOI 10.1109/ICEDEG70169.2026.11695404 | related Swiss traffic + local LLM work; not cited in the report since 30 Dec 2026 | verified (metadata + abstract, 30 Dec 2026; DOI now in OpenAlex) |
| hudec2018 | Hudec, M., Bednárová, E., Holzinger, A. (2018). Augmenting statistical data dissemination by short quantified sentences of natural language. J. Official Statistics 34(4), 981–1010. DOI 10.2478/jos-2018-0048 (open access, CC BY-NC-ND 3.0) | validity Eqs. (5)–(8) p. 986; **Qc = t(v, C) if C ≥ 0.5, else 0**, Eq. (9) p. 987; coverage Eqs. (A.3)–(A.4) with suggested r1 = 0.02, r2 = 0.15, p. 1002 | verified (full text, PDF supplied by Nikhil) |
| hudec2017 | Hudec, M. (2017). Merging Validity and Coverage for Measuring Quality of Data Summaries. In *Information Technology and Computational Physics*, Advances in Intelligent Systems and Computing, Springer, 71–85. DOI 10.1007/978-3-319-44260-0_5 | origin of the validity-coverage merge; cited only as attributed by hudec2018 Eq. (9) and hudec2022 p. 333 | verified (metadata); body paywalled, optional to read |
| hudec2022 | Hudec, M., Malovcová, K., Trumic, R., Rakovská, E. (2022). A New Quality Measure and Visualization of the Short-Quantified Sentences of Natural Language on Maps – A Case on COVID-19 Data. Informatica 33(2), 321–342. DOI 10.15388/22-INFOR492 (open access) | validity Eqs. (5)–(6) p. 325; regional ordinal-sum measure Eqs. (7)–(16) pp. 327–331; coverage Eqs. (18)–(19) p. 332 | verified (full text, typeset PDF) |
| wu2010 | Wu, D., Mendel, J. M., Joo, J. (2010). Linguistic summarization using IF-THEN rules. FUZZ-IEEE 2010, 1–8. DOI 10.1109/FUZZY.2010.5584500 | origin of the coverage function f (as attributed by hudec2022) | verified (metadata + abstract) |
| kacprzyk2009 | Kacprzyk, J., Zadrożny, S. (2009). Protoforms of Linguistic Database Summaries as a Human Consistent Tool for Using Natural Language in Data Mining. Int. J. Software Science and Computational Intelligence 1(1), 100–111. DOI 10.4018/jssci.2009010107 | validity formula, as attributed by pincay2021 Eq. (2) | verified (metadata); body paywalled |
| yager1982 | Yager, R. R. (1982). A new approach to the summarization of data. Information Sciences 28(1), 69–86. DOI 10.1016/0020-0255(82)90033-0 | origin of LS; validity as attributed by hudec2022 Eqs. (5)–(6) | verified (metadata); body paywalled |
| eida2026 | Eida, M. M., Anand, G., Singh, A., Maskharashvili, A. (2026). From Tables to Quantified Statements: Evaluating LLM Inference Generation through Executable Verification. arXiv 2609.23966v1 (21 Sep 2026), preprint | crisp checker baseline; "most" = more than half (§2.2); gap: vague quantifiers, graded truth, real data | verified (preprint full text) |
| gaitan2025 | Gaitán-Guerrero, J. F., Martínez-Cruz, C., Espinilla, M., Díaz-Jiménez, D., López, J. L. (2025). A novel fine-tuning and evaluation methodology for large language models on IoT raw data summaries (LLM-RawDMeth): A joint perspective in diabetes care. Computer Methods and Programs in Biomedicine 269, 108878. DOI 10.1016/j.cmpb.2025.108878 | LLMs + fuzzy LS; no truth recomputation of LLM quantifiers | verified |
| wrede2023 | Wrede, C., Winands, M. H. M., Smirnov, E., Wilbik, A. (2023). Towards Explainable Linguistic Summaries. 2023 IEEE Int. Conf. on Fuzzy Systems (FUZZ-IEEE), 1–6. DOI 10.1109/FUZZ52849.2023.10309707 | LS as XAI: roadmap, five challenges; user tests needed because people misjudge their own understanding (§V) | verified (abstract, §§I–III and V, 30 Dec 2026) |
| plenary2022 | Kaczmarek-Majer, K., Casalino, G., Castellano, G., Dominiak, M., Hryniewicz, O., Kamińska, O., Vessio, G., Díaz-Rodríguez, N. (2022). PLENARY: Explaining black-box models in natural language through fuzzy linguistic summaries. Information Sciences 614, 374–399. DOI 10.1016/j.ins.2022.10.010 | LS as XAI: a neural classifier is explained through SHAP, and the SHAP values are put into fuzzy linguistic summaries. Everything beyond the abstract comes from kaczmarek2022 (next row) | verified (abstract, and the slides of the first author, 30 Dec 2026); **full text not read**. The article is open access (CC BY-NC-ND), but the publisher and the repositories in Granada (hdl.handle.net/10481/79174) and Bari (hdl.handle.net/11586/412970) refused automated access; the PDF opens in a normal browser |
| kaczmarek2022 | Kaczmarek-Majer, K., Hryniewicz, O. (2022). Fuzzy linguistic summaries for partially-labeled data streams and their application in monitoring of mental health. Seminar slides, 46 slides, PDF dated 1 Dec 2022. https://bipolar.ibspan.waw.pl/news-folder/sem.pdf | what PLENARY does, in the words of its first author; the slides reproduce tables of the article. Three steps: classifier, SHAP, summaries (slides 18–20); example sentence (21); criteria and expert questionnaires (9–10, 22–25); four patients (31); article Table 6: summaries kept with degree of truth > 0.1 and degree of focus (mean membership in R) > 0.05, with support and an expert rating of usefulness (36); article Table 7, symptoms: truth > 0.1 only (37); article Table 9: questionnaires answered by a domain expert (39); summaries of local explanations are future work (45). The authors' code (github.com/kasiakaczmarek/plenary) computes the same measures | verified (text of all slides, and slides 18, 21, 31–32 and 36–39 as images, 30 Dec 2026) |
| transportfocus2015 | Transport Focus, Office of Rail and Road (2015). Train punctuality: the passenger perspective. Report, November 2015. https://www.transportfocus.org.uk/?p=4139 | perceived vs official "on time" (passengers expect within one minute, not the industry's 5 or 10 min); overall satisfaction falls 1.5 percentage points per minute of lateness, 3 among commuters | verified (summary page, re-read 30 Dec 2026) |
| spolaor2020 | Spolaor, S., Fuchs, C., Cazzaniga, P., Kaymak, U., Besozzi, D., Nobile, M. S. (2020). Simpful: A User-Friendly Python Library for Fuzzy Logic. Int. J. Computational Intelligence Systems 13(1), 1687–1698. DOI 10.2991/ijcis.d.201012.002 (CC BY-NC 4.0) | library used in pincay2021 and in our invariant I2 | verified |
| spycher2026 | Spycher, J., Portmann, E. (2026). The Limits of Crispness: A Systematic Evaluation and New Perspective for Open Government Data (OGD) Taxonomies. In *Computational Intelligence* (IJCCI 2025), CCIS, Springer, 557–567. DOI 10.1007/978-3-032-15632-7_31 | crisp vs fuzzy framing (Human-IST) | verified (metadata) |
| colombo2024 | Colombo, M. (2024). Phenotropic Interaction: Improving Interfaces with Computing with Words and Perceptions. Fuzzy Management Methods, Springer, Cham. DOI 10.1007/978-3-031-42819-7 | CWW in citizen interfaces (Human-IST) | verified (metadata + publisher summary) |
| zadeh1996 | Zadeh, L. A. (1996). Fuzzy logic = computing with words. IEEE Transactions on Fuzzy Systems 4(2), 103–111. DOI 10.1109/91.493904 | origin of computing with words (words as labels of fuzzy granules) | verified (metadata + abstract, 27 Nov 2026) |
| mendel2010 | Mendel, J. M., Wu, D. (2010). Perceptual Computing: Aiding People in Making Subjective Judgments. Wiley-IEEE Press. DOI 10.1002/9780470599655 | the Perceptual Computer (Per-C) as an architecture for CWW systems; cite for the Per-C by name only | verified (metadata) |
| mendel2007 | Mendel, J. M. (2007). Computing with Words: Zadeh, Turing, Popper and Occam. IEEE Computational Intelligence Magazine, 2(4), 10-17. DOI 10.1109/MCI.2007.9066897 | words as interval type-2 sets from survey data; Turing-like validation by people; cite in limitations | verified (metadata, course reading) |
| hevner2004 | Hevner, A. R., March, S. T., Park, J., Ram, S. (2004). Design Science in Information Systems Research. MIS Quarterly 28(1), 75–106. DOI 10.2307/25148625 | design-science framing of the prototype (artefact built and evaluated) | verified (metadata + abstract) |
| bav2026 | Bundesamt für Verkehr BAV (2026). Qualitätsmesssystem im regionalen Personenverkehr (QMS RPV): Analyse der Daten 2025. Bern, May 2026, Aktenzeichen BAV-313.42-1/5/8/4/32. https://www.bav.admin.ch/dam/de/sd-web/EumtSAzzCpCw/qms_rpv_bericht_bav_2025.pdf | official Swiss punctuality definition: a trip is punctual if it arrives less than three minutes after the scheduled time (§1, p. 3), the crisp rule of D-007; applies to all operators in regional passenger transport | verified (definition read) |
| sbb2026 | SBB (2026). Facts and Figures: Punctuality. https://reporting.sbb.ch/en/punctuality (accessed 13 and 30 Dec 2026) | 94.1 % of passenger trains punctual in 2025, 3-minute rule, trains cancelled at short notice count as not on time; by month, for the network and four regions. **Connection punctuality** 98.6 % in 2025: share of guaranteed connections for which the intended interchange time between two trains was provided; connections over 30 min not counted | verified (web page and its footnotes read, 30 Dec 2026) |
| peffers2007 | Peffers, K., Tuunanen, T., Rothenberger, M. A., Chatterjee, S. (2007). A Design Science Research Methodology for Information Systems Research. J. Management Information Systems 24(3), 45–77. DOI 10.2753/MIS0742-1222240302 | DSR process in six steps: problem identification and motivation, objectives for a solution, design and development, demonstration, evaluation, communication | verified (metadata + abstract, 30 Dec 2026) |
| ruspini1969 | Ruspini, E. H. (1969). A new approach to clustering. Information and Control 15(1), 22–32. DOI 10.1016/S0019-9958(69)90591-9 | origin of the name "Ruspini partition" (fuzzy-set representation of clusters); the sum-to-one condition is ours to state (methods §1), not checked in the body | verified (metadata + abstract, 30 Dec 2026) |
| keyhani2012 | Keyhani, M. H., Schnee, M., Weihe, K., Zorn, H.-P. (2012). Reliability and Delay Distributions of Train Connections. ATMOS'12, OASIcs 25, 35–46. DOI 10.4230/OASIcs.ATMOS.2012.35 (open access) | reliability rating of a connection in per cent from delay distributions, validated on real German delays | verified (abstract + §1, 30 Dec 2026) |
| stratilsauer2025 | Stratil-Sauer, N., Breyer, N. (2025). Probabilistic modeling of delays for train journeys with transfers. J. Public Transportation 28, 100146. DOI 10.1016/j.jpubtr.2025.100146 (open access; arXiv 2504.17479) | journey planners usually give no reliability information (§1); a full delay distribution is difficult to communicate to travellers (§2); trained on four Swedish stations, tested on two others; accurate for nine of ten tested journeys (abstract) | verified (abstract, §§1–2 and 7 of the arXiv version, 30 Dec 2026) |
| parbo2016 | Parbo, J., Nielsen, O. A., Prato, C. G. (2016). Passenger Perspectives in Railway Timetabling: A Literature Review. Transport Reviews 36(4), 500–526. DOI 10.1080/01441647.2015.1113574 | passenger delays often larger than train delays; certainty valued over shorter travel time; train punctuality alone gives an unfair picture | verified (metadata + abstract, 30 Dec 2026) |
| dekeizer2015 | de Keizer, B., Kouwenhoven, M., Hofker, F. (2015). New Insights in Resistance to Interchange. Transportation Research Procedia 8, 72–79. DOI 10.1016/j.trpro.2015.06.043 (open access) | Dutch stated-preference survey: reference penalty of a train change 23 min (incl. 2 min transfer time), against 10 min assumed before; depends on transfer time and frequency of the connecting service | verified (metadata + abstract, 30 Dec 2026) |
| jacovi2020 | Jacovi, A., Goldberg, Y. (2020). Towards Faithfully Interpretable NLP Systems: How Should We Define and Evaluate Faithfulness? ACL 2020, 4198–4205. DOI 10.18653/v1/2020.acl-main.386 (open access) | faithfulness (accurately represents the reasoning behind the prediction) vs plausibility (convincing to people) (§§1–2) | verified (abstract, §§1–2, 30 Dec 2026) |
| rudin2019 | Rudin, C. (2019). Stop explaining black box machine learning models for high stakes decisions and use interpretable models instead. Nature Machine Intelligence 1(5), 206–215. DOI 10.1038/s42256-019-0048-x (arXiv 1811.10154) | post-hoc explanations cannot be fully faithful; interpretable models provide their own faithful explanations (§§1–2) | verified (abstract, §1 and part of §2 of the arXiv version, 30 Dec 2026) |
| artan2026 | Artan, M. Ş., Şahin, İ. (2026). Fuzzy States to Enhance Train Delay Prediction of Markov Chains. IET Intelligent Transport Systems 20(1), e70159. DOI 10.1049/itr2.70159 (open access) | crisp delay states treat nearby delays as quite different; fuzzy states lower the prediction error (Dutch network) | verified (metadata + abstract, 30 Dec 2026); open access, but the publisher refused automated access, body not read |
| brenga2014 | Brenga, C., Celotto, A., Senatore, S. (2014). Fuzzy Linguistic Quality Assessment for Public Transport Domain. INCoS 2014, 125–132. DOI 10.1109/INCoS.2014.52 | CWW aggregation of customers' questionnaire answers on bus service quality, for the company | verified (metadata + abstract, 30 Dec 2026); no open copy found, body not read |
| trivino2010 | Trivino, G., Sanchez, A., Montemayor, A. S., Pantrigo, J. J., Cabido, R., Pardo, E. G. (2010). Linguistic description of traffic in a roundabout. FUZZ-IEEE 2010, 1–8. DOI 10.1109/FUZZY.2010.5584060 | linguistic description of traffic in a roundabout from video images | verified (metadata + abstract in OpenAlex, 30 Dec 2026); no open copy found, body not read |
| alvarez2012 | Alvarez-Alvarez, A., Sanchez-Valdes, D., Trivino, G., Sánchez, Á., Suárez, P. D. (2012). Automatic linguistic report of traffic evolution in roads. Expert Systems with Applications 39(12), 11293–11302. DOI 10.1016/j.eswa.2012.04.025 | linguistic reports of traffic for traffic managers, cited as summarised by pincay2021 §2.2, p. 170 | verified (metadata, 30 Dec 2026); no open copy and no abstract in OpenAlex or Semantic Scholar, publisher page refused automated access. Body not read, so the report says "as summarised by" pincay2021 |
| wilbik2014 | Wilbik, A., Kaymak, U., Keller, J. M., Popescu, M. (2014). Evaluation of the Truth Value of Linguistic Summaries – Case with Non-monotonic Quantifiers. In *Intelligent Systems'2014*, Advances in Intelligent Systems and Computing, Springer, 69–79. DOI 10.1007/978-3-319-11313-5_7 | a dedicated method for the truth of summaries with non-monotonic quantifiers ("a few", "about a half"); cited only for this | verified (metadata; abstract only as excerpts in search results, 30 Dec 2026); body paywalled |
| boran2016 | Boran, F. E., Akay, D., Yager, R. R. (2016). An overview of methods for linguistic summarization with fuzzy sets. Expert Systems with Applications 61, 356–377. DOI 10.1016/j.eswa.2016.05.044 | overview; the abstract says that "the most crucial step in linguistic summarization is certainly the evaluation of linguistic summaries" | verified (metadata + abstract, wording checked again on avesis.gazi.edu.tr, 30 Dec 2026); body paywalled |
| smits2018 | Smits, G., Nerzic, P., Pivert, O., Lesot, M.-J. (2018). Efficient Generation of Reliable Estimated Linguistic Summaries. FUZZ-IEEE 2018, 1–8. DOI 10.1109/FUZZ-IEEE.2018.8491604 | share estimated from database statistics without a data scan; **confidence degree** of a sentence: higher the closer the estimated share lies to the middle of the core of the quantifier (§V-B, Eq. (5)). It concerns the estimation error against a full scan, not a sampling interval | verified (open author version, hal-01854298: §V-B read, §VI-A in part, the rest searched for "sampl", "interval" and "error", 30 Dec 2026) |
| mosteller1990 | Mosteller, F., Youtz, C. (1990). Quantifying Probabilistic Expressions. Statistical Science 5(1), 2–12. DOI 10.1214/ss/1177012242 | review of 20 studies; the stems frequent, probable, likely and often, with modifiers, give roughly equivalent sets of means. No single value is cited: Table 1 was not read | verified (metadata + abstract, 30 Dec 2026) |
| cameron2015 | Cameron, A. C., Miller, D. L. (2015). A Practitioner's Guide to Cluster-Robust Inference. J. Human Resources 50(2), 317–372. DOI 10.3368/jhr.50.2.317 | reference for cluster-robust standard errors | verified (metadata, 30 Dec 2026) |
| wilson1927 | Wilson, E. B. (1927). Probable Inference, the Law of Succession, and Statistical Inference. JASA 22(158), 209–212. DOI 10.1080/01621459.1927.10502953 | origin of the Wilson interval | verified (metadata, 30 Dec 2026) |
| clopper1934 | Clopper, C. J., Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. Biometrika 26(4), 404–413. DOI 10.1093/biomet/26.4.404 | origin of the exact binomial interval | verified (metadata, 30 Dec 2026) |
| efron1979 | Efron, B. (1979). Bootstrap Methods: Another Look at the Jackknife. The Annals of Statistics 7(1), 1–26. DOI 10.1214/aos/1176344552 | origin of the bootstrap | verified (metadata, 30 Dec 2026) |
| istdaten2026 | Business Office SKI. Actual Data (Ist-Daten, version 2). opentransportdata.swiss, dataset ist-daten-v2 | data source; files and checksums in docs/data.md §1 | verified (dataset page read 30 Dec 2026) |
| hrdf2026 | Business Office SKI. Timetable 2026 (HRDF), Format 5.4, release of 29 September 2026. opentransportdata.swiss, dataset timetable-54-2026-hrdf | data source (transfer times); docs/data.md §7 | verified (dataset page read 30 Dec 2026) |
| servicepoints2026 | Business Office SKI. Service Points. opentransportdata.swiss, dataset service-point-v2 | data source (cantons); docs/data.md §2 | verified (dataset page read 30 Dec 2026) |
| zheng2014 | Zheng, Y., Capra, L., Wolfson, O., Yang, H. (2014). Urban Computing: Concepts, Methodologies, and Applications. ACM TIST 5(3), 1–55. DOI 10.1145/2629592 | definition of urban computing in the introduction | verified (metadata + abstract in OpenAlex, 30 Dec 2026); body not read |

## Search: a sampling interval on the truth of a summary (30 Dec 2026)

Three keyword searches in OpenAlex: two in titles, abstracts and keywords (35 and 11 results), one in
full texts (1373 results, the first 200 titles read). Terms: linguistic summaries /
summarization, quantified sentences, fuzzy quantifier, protoform, combined with confidence
interval, sampling error, sample size, standard error, bootstrap, statistical inference. No title
or abstract we opened puts a sampling interval on the share behind a summary. Nearest: smits2018 (above) and
Aydoğan et al. (2018, DOI 10.1142/S0218488518500101, Z-numbers for probabilistic uncertainty in
the data; abstract read, not cited). A keyword search cannot prove absence; the report says "we
found no earlier work", with the date. A fourth search (linguistic summaries and traffic,
transport or railway; 26 results) gave no summaries of train punctuality.

## Discrepancy in pincay2021's reference list (UC-002)

pincay2021 (reference list, p. 176) cites the JOS paper as "Hudec, M., Bednárová, E., and
Holzinger, A. (2020a) … JOS, 36(4)". The DOI 10.2478/jos-2018-0048 and the PDF give
**34(4), 2018, pp. 981–1010**. We cite the DOI version (hudec2018).

## Does Pincay (2022) already study regions or quality measures? (UC-002, issue #53)

**No, neither.** Checked on 4 Dec 2026 in the full text of chapter 4 (pp. 59–87) and by a
text search of the whole book for "coverage", "quality", "validity", "region" and "Hudec".
Page numbers are the printed book pages.

- **Same method as pincay2021.** §4.2 is the book version of pincay2021 (its figures and
  Table 4.3 are "adapted from" it). Summaries are selected by validity alone: the
  summarization task is "find Q, S, R subject to v(Q, S, R) ≥ β" (Eq. 4.4, p. 77), validity
  is the Kacprzyk–Zadrożny truth value (Eq. 3.6, p. 40), and only summaries with v ≥ 0.6
  are kept (p. 78). Quantifiers are few / about half / most (p. 77).
- **No quality measures.** Hudec's coverage, validity × coverage (Qc) or any other quality
  measure do not appear in chapter 4 or anywhere else in the book. The one use of
  "coverage" (§3.1.5, p. 44) is a design criterion for linguistic variables: every value
  of the universe must be represented by some fuzzy set. It is not a summary measure.
- **No restricted summaries.** For the incident database, "the linguistic expressions for
  restriction R̄ were not taken into consideration as they did not add value" (p. 78).
- **Local subsets, but no regional validity.** Summaries were also mined for subsets: for
  one highway (A12, three example summaries with their validity, p. 80) and, for the Bern
  criticality data, for each daypart, where "the valid summaries were almost the same for
  each daypart" (p. 81). These are separate minings of a subset, not restricted summaries.
  Apart from that one-sentence remark on the dayparts, the local summaries are not compared
  with the network-wide ones. There is no regional quality measure and no masking analysis.
- **"Region" in the chapter means traffic zones, not summary quality.** §4.1 scores the
  traffic criticality of geohash zones in Bern with an interval type-2 fuzzy system (the
  IFSA-EUSFLAT 2021 paper, DOI 10.2991/asum.k.210827.061). Its future work concerns
  handling "the uncertainty of data of larger regions", possibly with region-specific
  inference systems (p. 74). That is about the criticality score, not about linguistic
  summaries.
- **User evaluation.** Twenty respondents, 95 % of whom reported no experience with
  traffic-data analysis, compared the maps with and without summaries (§4.2.6, p. 83).
  Most found the summaries helpful, but about 60 % said they "could be more informative if
  they were more detailed", and the author concludes that they were "not detailed enough
  to have a deep understanding of the data" (p. 84). This supports the motivation for
  local summaries about a passenger's own trip, but it is about perceived usefulness, not
  about quality measures.

**Consequence for SRQ1:** the framing holds. pincay2021 (§5, p. 175) names quality measures
and validity by region as future work, and the 2022 chapter does not carry out either.
Related work may say that the line of work continued with geospatial traffic data, mined
separate summaries for single highways and dayparts, and evaluated perceived usefulness
with users, without quality measures or a comparison of local and network-wide summaries.
No "builds on" change to `docs/PROJECT.md` is needed (it makes no "first" claim).

## What can be reused from Stat-to-Text (eida2026)? (UC-002)

**Code: nothing, for now.** On 27 Nov 2026 the repository named in the paper
(github.com/maimm2/Stat-To-Text) is **empty**: no files, no README and **no licence**.
We checked by cloning it and on the GitHub page. The arXiv paper's footnote says code and
results are released on GitHub but gives no link, and the arXiv record shows no licence.

So:

- **No code may be copied.** Without a licence, default copyright applies.
- **What we reuse is the published method, re-implemented and cited, not copied:**
  - the set-based truth conditions (§2.2), e.g. most(R, S) iff |R ∩ S| > ½|R|, which is our
    crisp "most" (more than half) in the crisp official view;
  - the idea of checking each quantified statement against the source data (§4, step 2).
- **Where we differ:** we add graded truth and real Ist-Daten; their data are 100
  synthetic tables of 15 rows (§3).
- **Prompts.** Their prompts (Appendix A.1–A.4: table generation, inference generation,
  Python verification prompts) may be described and cited. Do not paste them verbatim into
  our code or paper unless a licence appears.
- **Check again before submission.** If code with a licence appears before the deadline,
  re-check this paragraph (UC-042 / UC-072).
