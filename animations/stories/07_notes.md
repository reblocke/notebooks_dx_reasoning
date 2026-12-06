## Mathematical notes

The comparison is treatment minus control for all originally assigned participants in an individually, completely randomized trial with balanced arm sizes, consistency, no interference and complete outcomes. Write Yᵢ(1) and Yᵢ(0) for a participant’s two potential outcomes. The finite-cohort assignment effect is Δ = meanᵢ[Yᵢ(1) − Yᵢ(0)]. Randomization reveals one of those outcomes per person.

Let D(v) be the treated mean minus the control mean, and sᵢ any common prediction from baseline information fixed with respect to allocation. Linearity gives D(Y − s) = D(Y) − D(s). Each group is a random half of the same cohort, so each group’s expected score mean is the cohort score mean. Thus E[D(s)] = 0. The expectation of the raw difference is the mean of Y(1) minus the mean of Y(0). Taking the expectation of the **entire** subtraction gives E[D(Y − s)] = Δ, including when individual effects vary. An observed trial can have a large score gap.

For the constant additive effects in these fixtures let rᵢ = Yᵢ(0) − sᵢ. The exact variance over assignments is (1/n₁ + 1/n₀) S²ᵣ, where S²ᵣ uses the finite-cohort denominator N−1. The empirical variance over the enumerated assignment distribution uses its full probability mass, or denominator 12,870 for BP. This yields SEs 10, 8, 6 and √208 mmHg for the raw, single, rich and reverse rules. With a rich score the ratio of variances is 36/100. Its reciprocal is 2.78. A heterogeneous-effect example verifies the expectation separately; its variance need not satisfy this simplified identity.

In the selected assignment, standardize using mₐ(xᵢ) = sᵢ + mean(Y − s | A=a). Average those predictions over the same sixteen people in both scenarios. The mean forecast cancels from the contrast. Standardized control and treatment means are 145.29 and 139.71 mmHg. Other fitted models and designs require their own justification and appropriate uncertainty estimators. The model here fixes the baseline score coefficient at one.

The 100-per-arm example assumes independent observations, the same illustrative arm SDs, a chosen estimate of −5 mmHg in both analyses, and a normal multiplier of 1.96. The unadjusted interval is [−10.54, +0.54] and the rich interval is [−8.33, −1.67] mmHg. These hypothetical intervals illustrate width. The enumeration tests of the smaller cohort establish no interval-coverage claim.

In the binary example, stratum control risks are 10% and 60%. A common conditional odds ratio of 0.50 gives treatment risks of 5.26% and 42.86%. Averaging each arm’s risks using equal stratum weights gives 35.00% and 24.06%. Converting those risks to odds gives a marginal odds ratio of 0.5884 and a marginal risk difference of −10.94 percentage points.

## Sources for trial appraisal

- Holmberg and Andersen. *Adjustment for Baseline Characteristics in Randomized Clinical Trials*. [JAMA, 2022](https://doi.org/10.1001/jama.2022.21506)
- US FDA. *Adjusting for Covariates in Randomized Clinical Trials for Drugs and Biological Products*. The guidance discusses prespecified prognostic baseline covariates in randomized parallel-group drug and biological trials. [Final guidance, 2023](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/adjusting-covariates-randomized-clinical-trials-drugs-and-biological-products)
- Lin. *Agnostic notes on regression adjustments to experimental data*. Guarantees for fitted regression depend on the estimator and design. [Annals of Applied Statistics, 2013](https://doi.org/10.1214/12-AOAS583)
- Bartlett. *Covariate adjustment and estimation of mean response in randomised trials*. [Pharmaceutical Statistics, 2018](https://doi.org/10.1002/pst.1880)
- Schuler and colleagues. *Increasing the efficiency of randomized trial estimates via linear adjustment for a prognostic score*. Their method fits the score coefficient. [International Journal of Biostatistics, 2022](https://doi.org/10.1515/ijb-2021-0072)
- Daniel, Zhang and Farewell. *Making apples from oranges*. Marginal and conditional odds ratios can differ in a randomized trial with the same stratum mix. [Biometrical Journal, 2021](https://doi.org/10.1002/bimj.201900297)

All participant data, effects, and forecasts in the film are synthetic.
