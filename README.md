# football-vs-politics-turkey
Does football bury politics? Match nights and the lifespan of political topics on Turkish Twitter (2022-2023)

## Research Question
Do major football matches shorten how long political topics stay on Turkey's Twitter trending list?

The year leading up to 2023 elections was full of political crises. A common belief in Turkey is that big football matches pull public attention away from politics. My aim in this project is to test that belief with data.

The project measures the visibility of political topics: how long they stay on the trending list and how high they rank. It doesn't measure what people think about politics or how they vote.

## Motivation and related work
* Crowding out: Eisensee and Strömberg (2007) found that natural disasters receive less media attention when they occur during major events like the Olympic Games. This can also affect whether the U.S. provides disaster relief. Based on this idea, our project explores whether something similar happens on Twitter: do people talk less about politics when football attracts more attention?

* Strategic Timing: Durante and Zhuravskaya (2018) and Djourelova and Durante (2022) found that politicians sometimes choose to take unpopular actions when the media is focused on other events. Djourelova and Durante also highlighted the importance of predictable events in this process. Since football matches are scheduled months in advance, they provide a useful way to study how predictable events can distract public attention.

* Collective attention. Lorenz-Spreen et al. (2019) found that different topics compete for people's limited attention and that topics on Twitter stay popular for shorter periods than before. Twitter's trending list is a good example of this competition because only a limited number of topics can appear on the list at any given time.

These effects have been studied for traditional news media and for Twitter in general. To my knowledge, the crowding out of politics by sports on social media has not been tested for Turkey.

## Data
* #Seçim2023 dataset (ViralLab, Sabancı University; Najafi et al., 2024, Scientific Reports, doi:10.1038/s41598-024-58006-w; data on Harvard Dataverse, CC0).
  * Turkey-wide trending topics, July 2022 – June 2023: 46,247 snapshots of the top ~50 trending topics, with 2.25 million rows and 45,583 unique topics in total. There are no missing days. Snapshots were taken about every 15 minutes until October 2022 and about every 10 minutes after that. To keep months comparable, all analyses use a common 15-minute time grid. The 12-month window covers the whole 2022–23 football season, the summer break before it, the election campaign and the period right after the elections.
  * The dataset's list of political accounts (TwitterAccountList.csv), with more than 1,500 politicians and parties, used to help identify political topics.

## Planned Methodology

### 1. Topic Labeling

I will label every unique topic that appears in the top 10 as **political**, **sports**, or **other**. A topic can belong to more than one category. For example, if a football match leads to a political controversy, it will be labeled as both sports and political.

Topics containing the names of politicians or political parties will be labeled automatically. For the remaining topics, I will use an LLM that also looks at the other topics trending at the same time to better understand the context.

To evaluate labeling accuracy, I will manually label a stratified random sample of 450 topics, with 150 topics from each category.

### 2. Trend Lifespan

For each political trend, I will track three main things:

- When it first enters the top 10.
- How long it stays in the top 10 (in minutes).
- The highest position it reaches.

The goal is to understand how long political topics remain visible and how their rankings change over time.

### 3. Match vs. Non-Match Periods

I will compare political trends that overlap with football matches to those that appear outside match times.

Since Twitter activity can vary throughout the day, week, and year, the comparison will account for the hour of the day, day of the week, and month. The summer break, when there are very few football matches, will also serve as an additional reference period.

### 4. Comparison with Other Non-Sports Topics

When football-related topics occupy more positions on the trending list, there is naturally less room for other topics.

To understand whether politics is particularly affected, I will also look at other non-sports topics, such as TV shows and celebrities. If political topics lose more visibility than these topics during football matches, this could suggest that football has a stronger effect on political attention.

I will use a difference-in-differences approach for this comparison.

### 5. Trend Trajectories

Following Lorenz-Spreen et al. (2019), I will examine how the rankings of political topics change before and after they reach their peak position.

The average ranking over time will be plotted separately for match and non-match periods to see whether political trends behave differently during football matches.

### 6. Machine Learning

I will also build machine learning models to predict how long a political topic will remain in the top 10.

The planned features are:

- Whether the trend overlaps with a football match.
- The time the trend first appears.
- Its initial rank.
- The number of sports topics on the trending list.
- The number of days until the election.

I plan to experiment with three approaches:

- Cox Proportional Hazards Model
- Random Survival Forest
- Gradient Boosting

Instead of randomly splitting the dataset, I will use the earlier months for training and the later months for testing. This will allow me to evaluate the models on unseen future observations.

Finally, I will examine feature importance to see how much match overlap contributes to the predictions compared to other factors.

## Hypotheses
H0: The lifespan of political trends does not differ between match times and non-match times.

H1: Political trends that overlap with major football matches stay on the trending list for a shorter time.

H2: The loss of visibility on match nights is larger for political topics than for other non-sports topics.

As an additional question, I check whether this effect gets weaker as the elections approach. In other words, does politics become harder to push aside during the campaign?

## Special Periods

I will handle two periods separately to avoid misleading results. These decisions will be made before analyzing the data.

- **February 2023 Earthquake:** I will exclude the weeks following the 6 February earthquake from the main analysis, as the earthquake dominated public attention and many football matches were postponed.
- **2022 World Cup (November–December 2022):** I will analyze this period separately because, even though Turkey did not participate in the tournament, the World Cup still attracted significant public attention.

## Case Studies

I will use several well-known political events to illustrate the findings:

- Meral Akşener leaving the opposition alliance (3–6 March 2023).
- Muharrem İnce withdrawing his candidacy (11 May 2023).
- Political endorsements before the second round of the presidential election (22–24 May 2023).

These cases will provide real-world examples of how political topics behave on Twitter. However, the main conclusions will be based on the analysis of all political trends, rather than a few selected events.

## Robustness Checks

To make sure the results are not driven by specific events or methodological choices, I will perform the following checks:

- **Placebo test:** I will shift match times by one week and repeat the analysis. If the observed effect is related to actual football matches, I would expect it to become weaker or disappear when using these artificial match times.
- **Topic categories and special periods:** I will repeat the analysis with and without topics labeled as both sports and political, as well as with and without the special periods mentioned above.
- **Organized hashtag campaigns:** I will flag potentially coordinated trends, such as hashtags that suddenly reach the top of the list and disappear shortly afterward. The analysis will be repeated with and without these topics.

## Possible Extensions

Depending on the initial findings, there are two additional directions I would like to explore.

### City-Level Analysis

The dataset also includes trending topics from 12 cities. Several of these cities, including Ankara, Antalya, Adana, Konya, Kayseri, and Gaziantep, had teams competing in the Süper Lig during the 2022–23 season.

One possible extension would be to compare a city's trending list during its local team's match with the trending lists of other cities at the same time. This could help account for differences related to the time of day and nationwide events.

### Strategic Timing

Following Djourelova and Durante (2022), another possible extension would be to investigate whether government announcements, such as increases in electricity prices, gas prices, or bridge tolls, occur more frequently on match days than would be expected by chance.

## Limitations

- Trending topics show which topics are visible on Twitter, but they do not tell us what people think or how they vote. This project focuses on political visibility rather than public opinion or election outcomes.
- The analysis cannot establish whether a political event or announcement was intentionally timed to coincide with a football match.
- Organized hashtag campaigns and bot activity may affect the trending list and introduce noise into the data.
- Tweet counts are missing for most topics, which makes it difficult to measure the actual volume of discussion.
- Twitter users are not necessarily representative of the general population.


## References

- Djourelova, M., & Durante, R. (2022). Media attention and strategic timing in politics: Evidence from U.S. presidential executive orders. *American Journal of Political Science*, 66(4), 813–834.
- Durante, R., & Zhuravskaya, E. (2018). Attack when the world is not watching? U.S. news and the Israeli-Palestinian conflict. *Journal of Political Economy*, 126(3), 1085–1133.
- Eisensee, T., & Strömberg, D. (2007). News droughts, news floods, and U.S. disaster relief. *The Quarterly Journal of Economics*, 122(2), 693–728.
- Lorenz-Spreen, P., Mønsted, B. M., Hövel, P., & Lehmann, S. (2019). Accelerating dynamics of collective attention. *Nature Communications*, 10, 1759.
- Najafi, A., Mugurtay, N., Zouzou, Y., Demirci, E., Demirkiran, S., Karadeniz, H. A., & Varol, O. (2024). First public dataset to study 2023 Turkish general election. *Scientific Reports*, 14, 8794.

## How to run

pip install -r requirements.txt

python src/load_trends.py      # merges the 12 monthly trend files and checks data quality

python src/extract_topics.py   # lists every topic that reached the top 10

python src/rule_labels.py      # rule-based first pass of political labeling
