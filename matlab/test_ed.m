function test_ed()
%TEST_ED Regression and independent equilibrium checks for run_ed.
%   Run with the matlab directory on the path. No files are written.
horizon = [300 800 300 1000];
root = fullfile(fileparts(mfilename('fullpath')), '..', 'src', 'edconsensus', 'data');
units = readtable(fullfile(root, 'agents.csv'));
signedSlope = [ones(10,1); -ones(19,1)] ./ (2 * units.quadratic);
fullPrice = sum(units.linear .* signedSlope) / sum(signedSlope);
outagePrice = sum(units.linear(1:28) .* signedSlope(1:28)) / sum(signedSlope(1:28));
assert(abs(fullPrice - 9.6229357407895) < 1e-10);
assert(abs(outagePrice - 9.6041520352543) < 1e-10);

for name = {'reference', 'physical', 'analytical'}
    mode = name{1};
    scenarios = run_ed('', mode);
    for c = 1:4
        T = scenarios{c};
        assert(isequal(size(T), [horizon(c)+1, 63]));
        assert(isequal(T.k, (0:horizon(c))'));
        assert(max(abs(T.time_s - T.k * 0.02)) < 1e-12);
        assert(all(isfinite(T{:,:}), 'all'));
        p = T{:,35:63};
        assert(max(abs(T.generation_mw - sum(p(:,1:10),2))) < 1e-8);
        assert(max(abs(T.demand_mw - sum(p(:,11:29),2))) < 1e-8);
        assert(max(abs(T.demand_mw - T.generation_mw - T.mismatch_mw)) < 1e-8);
        assert(abs(T.mismatch_mw(1) - 573.582) < 1e-8);
        assert(max(abs(p(1,:) - p(2,:))) < 1e-8);
        if strcmp(mode, 'physical')
            assert(all(p >= 0, 'all'));
        end
        if ~strcmp(mode, 'analytical')
            assert(all(abs(p) <= 2.5 * units.initial_mw' + 1e-8, 'all'));
        end

        % Both leaders see the original sample's demand minus generation.
        expected = (T.lambda_10(1) + T.lambda_11(1))/2 + 0.005*T.mismatch_mw(1);
        assert(abs(T.lambda_1(2) - expected) < 1e-10);
        expected = (T.lambda_1(1) + T.lambda_12(1))/2 + 0.005*T.mismatch_mw(1);
        assert(abs(T.lambda_11(2) - expected) < 1e-10);
    end

    % In topology II, node 17 averages only nodes 9 and 10.
    S = scenarios{2};
    assert(abs(S.lambda_17(2) - (S.lambda_9(1) + S.lambda_10(1))/2) < 1e-10);
    assert(min(scenarios{3}.p_2) == 100);
    assert(min(scenarios{3}.p_11) == 50);
    T = scenarios{4};
    offline = T.k >= 300 & T.k < 600;
    assert(all(T.p_29(offline) == 0 & T.lambda_29(offline) == 0));
    assert(T.p_29(T.k == 600) == T.p_29(1));
    assert(T.lambda_29(T.k == 600) == T.lambda_29(1));
    assert(max(abs(T.lambda_3(302:601) - T.lambda_23(301:600))) < 1e-10);
    assert(abs(T.mismatch_mw(301) - scenarios{1}.mismatch_mw(end) ...
        + scenarios{1}.p_29(end)) < 1e-8);

    if strcmp(mode, 'analytical')
        assert(abs(T.lambda_1(end) - fullPrice) < 1e-6);
        assert(abs(T.lambda_1(T.k == 599) - outagePrice) < 1e-6);
        assert(abs(T.p_29(end) - 19.69733228) < 1e-5);
        assert(min(T{end,35:44}) < 0);
    elseif strcmp(mode, 'reference')
        assert(abs(T.lambda_1(end) - 11.64065664) < 1e-6);
    else
        assert(abs(T.lambda_1(end) - 10.24192038) < 1e-6);
    end
end
disp('PASS: four dispatch cases in each of three modes.');
end
